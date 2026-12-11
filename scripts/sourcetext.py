# -*- coding: utf-8 -*-
"""sourcetext —— 把用户上传的资料转成模型可读的纯文本。

目标环境：Python 3.10+，**只允许标准库**（无 pypdf / PIL / libreoffice / pdftotext）。
支持格式：
  - PDF（自带极简解析器：对象扫描 + ObjStm + Flate/ASCIIHex/ASCII85/RunLength/LZW）
  - docx / xlsx / pptx（zip + xml.etree）
  - csv / tsv、html、json、rtf、纯文本（utf-8 / gb18030 / big5 / cp1252）
  - 图片：只读文件头取尺寸（image_info），不做 OCR

对外只暴露：TEXT_EXTS / IMAGE_EXTS / DOC_EXTS / kind_of / image_info / extract
所有入口都不抛异常，失败一律转成可读 note。
"""

import base64
import csv
import io
import json
import os
import re
import zipfile
import zlib
import xml.etree.ElementTree as ET
import html as _html
from html.parser import HTMLParser

# ---------------------------------------------------------------- 常量

TEXT_EXTS = {
    '.md', '.markdown', '.txt', '.text', '.log', '.csv', '.tsv', '.json',
    '.html', '.htm', '.xml', '.yaml', '.yml', '.srt', '.vtt', '.rtf',
}
IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.tif', '.tiff'}
DOC_EXTS = {
    '.pdf', '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt',
    '.odt', '.ods', '.odp',
}

# 抽出来的文字默认上限
DEFAULT_LIMIT = 400_000

# 各格式的硬上限
PDF_MAX_PAGES = 400
PDF_MAX_STREAM = 20 * 1024 * 1024     # 单个流解压后上限 20MB
SHEET_MAX_ROWS = 300
SHEET_MAX_COLS = 30
CSV_MAX_ROWS = 400
CSV_MAX_COLS = 30

# zip 成员（docx/xlsx/pptx 内部文件）解压上限，超过就跳过而不是读进内存
ZIP_MEMBER_CAP = 64 * 1024 * 1024
ZIP_SKIP_NOTE = '文档内部文件异常大，已跳过'


# ---------------------------------------------------------------- 类型判定

def _ext(name):
    """取小写扩展名（含点），没有就返回空串。"""
    base = os.path.basename(str(name or '')).strip().lower()
    i = base.rfind('.')
    return base[i:] if i >= 0 else ''


def kind_of(name):
    """把文件名归到九类之一：pdf|word|excel|ppt|csv|image|text|html|json|other"""
    ext = _ext(name)
    if ext == '.pdf':
        return 'pdf'
    if ext in ('.docx', '.doc', '.odt'):
        return 'word'
    if ext in ('.xlsx', '.xls', '.ods'):
        return 'excel'
    if ext in ('.pptx', '.ppt', '.odp'):
        return 'ppt'
    if ext in ('.csv', '.tsv'):
        return 'csv'
    if ext in IMAGE_EXTS:
        return 'image'
    if ext in ('.html', '.htm'):
        return 'html'
    if ext == '.json':
        return 'json'
    if ext in TEXT_EXTS:
        return 'text'
    return 'other'


# ---------------------------------------------------------------- 返回值

def _result(text, status, note, pages=0, encoding='', truncated=False):
    return {
        'text': text,
        'status': status,
        'note': note or '',
        'pages': int(pages or 0),
        'encoding': encoding or '',
        'truncated': bool(truncated),
    }


def _join_note(*parts):
    """把几段说明用中文分号拼起来，空段丢掉。"""
    return '；'.join([p for p in parts if p])


def _clean_text(s, collapse=True):
    """去掉控制字符 / 替换符，规范换行，压缩空行。"""
    if not s:
        return ''
    s = s.replace('\x00', '').replace('\ufffd', '')
    s = s.replace('\r\n', '\n').replace('\r', '\n')
    lines = s.split('\n')
    out = []
    blanks = 0
    for ln in lines:
        if collapse:
            ln = ' '.join(ln.split())
        else:
            ln = ln.rstrip()
        if not ln.strip():
            blanks += 1
            if blanks > 1:
                continue
            out.append('')
        else:
            blanks = 0
            out.append(ln)
    return '\n'.join(out).strip()


def _finish(text, status='ok', note='', pages=0, encoding='',
            limit=DEFAULT_LIMIT, collapse=True):
    """统一收尾：清洗、截断、补 note、定 status。"""
    text = _clean_text(text, collapse)
    truncated = False
    try:
        limit = int(limit)
    except Exception:
        limit = DEFAULT_LIMIT
    if limit <= 0:
        limit = DEFAULT_LIMIT
    if len(text) > limit:
        text = text[:limit].rstrip()
        truncated = True
        status = 'partial'
        note = _join_note(note, '内容较长，已截断到 %d 字' % limit)
    if not text:
        if status in ('ok', 'partial'):
            status = 'empty'
            note = note or '没有可提取的文字'
    elif status == 'empty':
        status = 'ok'
    return _result(text, status, note, pages, encoding, truncated)


# ---------------------------------------------------------------- 编码识别

def _decode_bytes(data):
    """按 BOM → utf-8 → gb18030 → big5 → cp1252 的顺序猜编码，返回 (文本, 编码名)。"""
    if not isinstance(data, (bytes, bytearray)):
        return str(data or ''), 'text'
    b = bytes(data)
    if b.startswith(b'\xef\xbb\xbf'):
        return b[3:].decode('utf-8', 'replace'), 'utf-8-sig'
    if b.startswith(b'\xff\xfe'):
        return b[2:].decode('utf-16-le', 'replace'), 'utf-16-le'
    if b.startswith(b'\xfe\xff'):
        return b[2:].decode('utf-16-be', 'replace'), 'utf-16-be'
    for enc in ('utf-8', 'gb18030', 'big5', 'cp1252'):
        try:
            return b.decode(enc), enc
        except (UnicodeDecodeError, LookupError):
            continue
    return b.decode('latin-1', 'replace'), 'latin-1'


# ---------------------------------------------------------------- 图片头

def _be16(b, i):
    return (b[i] << 8) | b[i + 1]


def _le16(b, i):
    return b[i] | (b[i + 1] << 8)


def _be32(b, i):
    return int.from_bytes(b[i:i + 4], 'big')


def _le32(b, i):
    return int.from_bytes(b[i:i + 4], 'little')


_JPEG_SOF = frozenset(list(range(0xC0, 0xD0)) + []) - {0xC4, 0xC8, 0xCC}


def _image_info(data):
    info = {'width': 0, 'height': 0, 'format': ''}
    if not data:
        return info
    b = data if isinstance(data, bytes) else bytes(data)
    n = len(b)
    # PNG
    if n >= 24 and b[:8] == b'\x89PNG\r\n\x1a\n' and b[12:16] == b'IHDR':
        info.update(width=_be32(b, 16), height=_be32(b, 20), format='png')
        return info
    # JPEG
    if n >= 4 and b[:2] == b'\xff\xd8':
        i = 2
        while i + 9 < n:
            if b[i] != 0xFF:
                i += 1
                continue
            marker = b[i + 1]
            if marker == 0xFF:
                i += 1
                continue
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seg = _be16(b, i + 2)
            if seg < 2:
                break
            if marker in _JPEG_SOF:
                info.update(width=_be16(b, i + 7), height=_be16(b, i + 5),
                            format='jpeg')
                return info
            i += 2 + seg
        info['format'] = 'jpeg'
        return info
    # GIF
    if n >= 10 and b[:6] in (b'GIF87a', b'GIF89a'):
        info.update(width=_le16(b, 6), height=_le16(b, 8), format='gif')
        return info
    # BMP
    if n >= 26 and b[:2] == b'BM':
        w = _le32(b, 18)
        h = _le32(b, 22)
        if h > 0x7FFFFFFF:
            h -= 1 << 32
        info.update(width=abs(w), height=abs(h), format='bmp')
        return info
    # WEBP
    if n >= 30 and b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        chunk = b[12:16]
        if chunk == b'VP8 ' and b[23:26] == b'\x9d\x01\x2a':
            info.update(width=_le16(b, 26) & 0x3FFF,
                        height=_le16(b, 28) & 0x3FFF, format='webp')
            return info
        if chunk == b'VP8L' and b[20] == 0x2F:
            v = _le32(b, 21)
            info.update(width=(v & 0x3FFF) + 1,
                        height=((v >> 14) & 0x3FFF) + 1, format='webp')
            return info
        if chunk == b'VP8X' and n >= 30:
            info.update(width=int.from_bytes(b[24:27], 'little') + 1,
                        height=int.from_bytes(b[27:30], 'little') + 1,
                        format='webp')
            return info
        info['format'] = 'webp'
        return info
    # TIFF
    if n >= 8 and b[:4] in (b'II*\x00', b'MM\x00*'):
        little = b[:2] == b'II'
        rd16 = _le16 if little else _be16
        rd32 = _le32 if little else _be32
        off = rd32(b, 4)
        if 0 < off < n - 2:
            cnt = rd16(b, off)
            for k in range(cnt):
                p = off + 2 + k * 12
                if p + 12 > n:
                    break
                tag = rd16(b, p)
                if tag not in (256, 257):
                    continue
                typ = rd16(b, p + 2)
                if typ == 3:
                    val = rd16(b, p + 8)
                elif typ == 4:
                    val = rd32(b, p + 8)
                else:
                    continue
                info['width' if tag == 256 else 'height'] = int(val)
            info['format'] = 'tiff'
            return info
        info['format'] = 'tiff'
        return info
    return info


def image_info(data):
    """读图片宽高。认不出就给 width/height 0，绝不抛异常。"""
    try:
        return _image_info(data)
    except Exception:
        return {'width': 0, 'height': 0, 'format': ''}


# ---------------------------------------------------------------- 表格工具

def _cell(v):
    s = '' if v is None else str(v)
    s = s.replace('\r', ' ').replace('\n', ' ').replace('|', '\\|')
    return ' '.join(s.split())


def _md_table(rows, header=True):
    """把二维数组渲染成 Markdown 表格（首行当表头）。"""
    rows = [list(r) for r in rows if r is not None]
    if not rows:
        return []
    width = max(len(r) for r in rows)
    if width <= 0:
        return []
    rows = [r + [''] * (width - len(r)) for r in rows]
    out = []
    for i, r in enumerate(rows):
        out.append('| ' + ' | '.join(_cell(c) for c in r) + ' |')
        if header and i == 0:
            out.append('|' + '|'.join([' --- '] * width) + '|')
    return out


# ---------------------------------------------------------------- 纯文本

def _extract_text(data, limit):
    if not data:
        return _finish('', 'empty', '文件是空的', limit=limit)
    text, enc = _decode_bytes(data)
    if not text.strip():
        return _finish('', 'empty', '文件里没有可读的文字', limit=limit, encoding=enc)
    return _finish(text, 'ok', '', limit=limit, encoding=enc, collapse=False)


# ---------------------------------------------------------------- CSV / TSV

def _guess_delim(text, fallback=','):
    head = [ln for ln in text.splitlines()[:5] if ln.strip()]
    if not head:
        return fallback
    best, best_n = fallback, -1
    for d in (',', ';', '\t', '|'):
        n = head[0].count(d)
        if n > best_n:
            best, best_n = d, n
    return best if best_n > 0 else fallback


def _extract_csv(data, limit, forced=None):
    if not data:
        return _finish('', 'empty', '文件是空的', limit=limit)
    text, enc = _decode_bytes(data)
    if not text.strip():
        return _finish('', 'empty', '文件里没有可读的内容', limit=limit, encoding=enc)
    delim = forced or _guess_delim(text)
    try:
        rows = list(csv.reader(io.StringIO(text, newline=''), delimiter=delim))
    except Exception:
        rows = [ln.split(delim) for ln in text.splitlines()]
    rows = [r for r in rows if any(str(c).strip() for c in r)]
    if not rows:
        return _finish('', 'empty', '文件里没有可读的内容', limit=limit, encoding=enc)
    total = len(rows)
    notes = []
    body = rows[:CSV_MAX_ROWS]
    if total > CSV_MAX_ROWS:
        notes.append('共 %d 行，已截断为前 %d 行' % (total, CSV_MAX_ROWS))
    wide = max(len(r) for r in body)
    if wide > CSV_MAX_COLS:
        body = [r[:CSV_MAX_COLS] for r in body]
        notes.append('列数超过 %d，已截断' % CSV_MAX_COLS)
    lines = _md_table(body)
    return _finish('\n'.join(lines), 'ok', _join_note(*notes),
                   limit=limit, encoding=enc)


# ---------------------------------------------------------------- JSON

def _extract_json(data, limit):
    if not data:
        return _finish('', 'empty', '文件是空的', limit=limit)
    text, enc = _decode_bytes(data)
    if not text.strip():
        return _finish('', 'empty', '文件里没有可读的内容', limit=limit, encoding=enc)
    try:
        obj = json.loads(text)
    except Exception:
        return _finish(text, 'ok', 'JSON 解析失败，已按纯文本返回',
                       limit=limit, encoding=enc, collapse=False)
    try:
        pretty = json.dumps(obj, ensure_ascii=False, indent=2)
    except Exception:
        return _finish(text, 'ok', 'JSON 无法重新排版，已按原文返回',
                       limit=limit, encoding=enc, collapse=False)
    # 缩进是 JSON 的可读性的一部分，这里保留行首空白
    return _finish(pretty, 'ok', '', limit=limit, encoding=enc, collapse=False)


# ---------------------------------------------------------------- RTF

_RTF_SKIP = (
    'fonttbl|colortbl|stylesheet|info|pict|object|header|footer|footerf|'
    'footere|headerl|headerr|themedata|colorschememapping|latentstyles|'
    'datastore|listtable|listoverridetable|rsidtbl|generator|xmlnstbl|'
    'filetbl|revtbl|pgptbl|pnseclvl|fldinst'
)


def _rtf_strip_groups(src):
    r"""删掉 {\*...} 和 fonttbl/colortbl 这类不产生正文的组。"""
    out = []
    i, n = 0, len(src)
    pat = re.compile(r'\{\s*\\(?:\*|(?:%s))\b' % _RTF_SKIP)
    while i < n:
        if src[i] == '{' and pat.match(src, i):
            depth = 0
            j = i
            while j < n:
                c = src[j]
                if c == '{':
                    depth += 1
                elif c == '}':
                    depth -= 1
                    if depth == 0:
                        j += 1
                        break
                j += 1
            i = j
            continue
        out.append(src[i])
        i += 1
    return ''.join(out)


_RTF_ESC = {'\\': '\\', '{': '{', '}': '}', 'n': '\n', 'r': '\r', 't': '\t'}


def _rtf_to_text(src):
    src = _rtf_strip_groups(src)
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == '\\':
            nxt = src[i + 1:i + 2]
            if nxt == "'":
                hexs = src[i + 2:i + 4]
                try:
                    out.append(bytes([int(hexs, 16)]).decode('cp1252', 'replace'))
                except Exception:
                    pass
                i += 4
                continue
            m = re.match(r'\\([a-zA-Z]+)(-?\d+)?[ ]?', src[i:])
            if m:
                word, param = m.group(1), m.group(2)
                if word in ('par', 'line', 'sect', 'page'):
                    out.append('\n')
                elif word == 'tab':
                    out.append('\t')
                elif word == 'u' and param:
                    code = int(param)
                    out.append(chr(code if code >= 0 else code + 65536))
                elif word == 'ldblquote':
                    out.append('\u201c')
                elif word == 'rdblquote':
                    out.append('\u201d')
                elif word == 'lquote':
                    out.append('\u2018')
                elif word == 'rquote':
                    out.append('\u2019')
                elif word == 'emdash':
                    out.append('\u2014')
                elif word == 'endash':
                    out.append('\u2013')
                i += m.end()
                continue
            if nxt:
                out.append(_RTF_ESC.get(nxt, ''))
                i += 2
                continue
            i += 1
            continue
        if c in '{}':
            i += 1
            continue
        out.append(c)
        i += 1
    return ''.join(out)


def _extract_rtf(data, limit):
    if not data:
        return _finish('', 'empty', '文件是空的', limit=limit)
    text, enc = _decode_bytes(data)
    if not text.strip():
        return _finish('', 'empty', '文件里没有可读的内容', limit=limit, encoding=enc)
    body = _rtf_to_text(text)
    return _finish(body, 'ok', '', limit=limit, encoding=enc)


# ---------------------------------------------------------------- HTML

_BLOCK_TAGS = frozenset((
    'p', 'div', 'section', 'article', 'header', 'footer', 'main', 'nav',
    'aside', 'blockquote', 'pre', 'ul', 'ol', 'dl', 'dd', 'dt', 'table',
    'thead', 'tbody', 'tfoot', 'figure', 'figcaption', 'form', 'hr',
    'address', 'fieldset', 'details', 'summary',
))
_SKIP_TAGS = frozenset(('script', 'style', 'template', 'noscript'))


class _HtmlText(HTMLParser):
    """把 HTML 压成纯文本 / 粗 Markdown：标题带 #，li 带 -，表格转 Markdown。"""

    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.lines = []
        self.buf = []
        self.prefix = ''
        self.title = ''
        self._in_title = False
        self._skip = 0
        self._table = None      # 正在收集的行
        self._row = None
        self._cell = None

    # -- 内部
    def _flush(self):
        s = ' '.join(''.join(self.buf).split())
        self.buf = []
        if s:
            self.lines.append(self.prefix + s)
        elif self.prefix and self.lines and self.lines[-1] == '':
            pass
        self.prefix = ''

    def _blank(self):
        self.lines.append('')

    # -- 回调
    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in _SKIP_TAGS:
            self._skip += 1
            return
        if self._skip:
            return
        if tag == 'title':
            self._in_title = True
            return
        if tag == 'br':
            self._flush()
            self.lines.append('')
            return
        if tag in _BLOCK_TAGS:
            self._flush()
            self.lines.append('')
            return
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self._flush()
            self._blank()
            self.prefix = '#' * int(tag[1]) + ' '
            return
        if tag == 'li':
            self._flush()
            self.prefix = '- '
            return
        if tag == 'tr':
            self._flush()
            if self._table is None:
                self._table = []
            self._row = []
            return
        if tag in ('td', 'th'):
            self._flush()
            self._cell = []
            return

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in _SKIP_TAGS:
            if self._skip:
                self._skip -= 1
            return
        if self._skip:
            return
        if tag == 'title':
            self._in_title = False
            return
        if tag in ('td', 'th'):
            if self._cell is not None:
                self._flush()
                if self._row is None:
                    self._row = []
                self._row.append(' '.join(''.join(self._cell).split()))
                self._cell = None
            return
        if tag == 'tr':
            self._flush()
            if self._row and self._table is not None:
                self._table.append(self._row)
            self._row = None
            return
        if tag == 'table':
            self._flush()
            if self._table:
                self.lines.append('')
                self.lines.extend(_md_table(self._table))
                self.lines.append('')
            self._table = None
            self._row = None
            return
        if tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self._flush()
            self.lines.append('')
            return
        if tag == 'li':
            self._flush()
            return
        if tag in _BLOCK_TAGS:
            self._flush()

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self.title += data
            return
        if self._cell is not None:
            self._cell.append(data)
            return
        self.buf.append(data)


def _extract_html(data, limit):
    if not data:
        return _finish('', 'empty', '文件是空的', limit=limit)
    raw, enc = _decode_bytes(data)
    if not raw.strip():
        return _finish('', 'empty', '文件里没有可读的内容', limit=limit, encoding=enc)
    parser = _HtmlText()
    try:
        parser.feed(raw)
        parser.close()
    except Exception:
        pass
    parser._flush()
    lines = [_html.unescape(ln).replace('\xa0', ' ') for ln in parser.lines]
    body = _clean_text('\n'.join(lines))
    title = ' '.join(_html.unescape(parser.title or '').split())
    if title and title not in body:
        body = '# ' + title + '\n\n' + body
    if not body.strip():
        return _finish('', 'empty', 'HTML 里没有可读的正文', limit=limit, encoding=enc)
    return _finish(body, 'ok', '', limit=limit, encoding=enc)


# ---------------------------------------------------------------- docx

_W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def _docx_para_text(p):
    """按顺序拼出一个段落的文字（含 tab / 软换行）。"""
    out = []
    for node in p.iter():
        tag = node.tag
        if tag == _W + 't':
            out.append(node.text or '')
        elif tag == _W + 'tab':
            out.append('\t')
        elif tag in (_W + 'br', _W + 'cr'):
            out.append('\n')
        elif tag == _W + 'noBreakHyphen':
            out.append('-')
    return ''.join(out)


def _docx_heading_level(style, ppr):
    s = (style or '').replace(' ', '').lower()
    m = re.match(r'^(?:heading|h|标题)(\d)$', s)
    if m:
        return max(1, min(3, int(m.group(1))))
    if ppr is not None:
        ol = ppr.find(_W + 'outlineLvl')
        if ol is not None:
            try:
                lv = int(ol.get(_W + 'val'))
            except Exception:
                lv = -1
            if 0 <= lv <= 2:
                return lv + 1
    return 0


def _docx_is_list(style, ppr):
    s = (style or '').lower()
    if 'list' in s or '列表' in (style or ''):
        return True
    return ppr is not None and ppr.find(_W + 'numPr') is not None


def _docx_blocks(el, lines):
    for child in list(el):
        tag = child.tag
        if tag == _W + 'p':
            ppr = child.find(_W + 'pPr')
            style = ''
            if ppr is not None:
                st = ppr.find(_W + 'pStyle')
                if st is not None:
                    style = st.get(_W + 'val') or ''
            text = _docx_para_text(child)
            if not text.strip():
                continue
            level = _docx_heading_level(style, ppr)
            if level:
                lines.append('#' * level + ' ' + ' '.join(text.split()))
            elif _docx_is_list(style, ppr):
                lines.append('- ' + ' '.join(text.split()))
            else:
                lines.extend(text.split('\n'))
        elif tag == _W + 'tbl':
            lines.append('')
            lines.extend(_docx_table(child))
            lines.append('')
        elif tag in (_W + 'sdt', _W + 'body', _W + 'sdtContent'):
            _docx_blocks(child, lines)


def _docx_table(tbl):
    rows = []
    for tr in tbl.findall(_W + 'tr'):
        cells = []
        for tc in tr.findall(_W + 'tc'):
            parts = []
            for p in tc.iter(_W + 'p'):
                t = ' '.join(_docx_para_text(p).split())
                if t:
                    parts.append(t)
            cells.append(' '.join(parts))
        if any(c.strip() for c in cells):
            rows.append(cells)
    return _md_table(rows)


def _open_zip(data):
    try:
        return zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        return None


def _zip_read(zf, name, notes, cap=ZIP_MEMBER_CAP):
    """按声明大小先卡一道，超上限的成员不读进内存，只记一条 note。"""
    try:
        info = zf.getinfo(name)
    except Exception:
        return b''
    if info.file_size > cap:
        if notes is not None and ZIP_SKIP_NOTE not in notes:
            notes.append(ZIP_SKIP_NOTE)
        return b''
    try:
        return zf.read(name)
    except Exception:
        return b''


def _extract_docx(data, limit):
    zf = _open_zip(data)
    if zf is None:
        return _finish('', 'unsupported', '无法打开 docx（不是有效的 Word 文件）',
                       limit=limit)
    notes = []
    xml = _zip_read(zf, 'word/document.xml', notes)
    if not xml:
        if notes:
            return _finish('', 'unsupported', _join_note(*notes), limit=limit)
        return _finish('', 'unsupported', 'docx 里找不到 word/document.xml',
                       limit=limit)
    try:
        root = ET.fromstring(xml)
    except Exception:
        return _finish('', 'unsupported', 'docx 的 XML 解析失败',
                       limit=limit)
    body = root.find(_W + 'body')
    lines = []
    _docx_blocks(body if body is not None else root, lines)
    text = '\n'.join(lines)
    if not text.strip():
        return _finish('', 'empty', 'docx 里没有可提取的文字',
                       note=_join_note(*notes), limit=limit)
    return _finish(text, 'ok', _join_note(*notes), limit=limit)


# ---------------------------------------------------------------- xlsx

_S = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
_R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_PR = '{http://schemas.openxmlformats.org/package/2006/relationships}'


def _xlsx_shared_strings(zf, notes):
    xml = _zip_read(zf, 'xl/sharedStrings.xml', notes)
    if not xml:
        return []
    try:
        root = ET.fromstring(xml)
    except Exception:
        return []
    out = []
    for si in root.iter(_S + 'si'):
        out.append(''.join((t.text or '') for t in si.iter(_S + 't')))
    return out


def _xlsx_sheets(zf, notes):
    """返回 [(sheet 名, zip 内路径)]，走 workbook.xml + rels。"""
    try:
        root = ET.fromstring(_zip_read(zf, 'xl/workbook.xml', notes))
    except Exception:
        return []
    rels = {}
    rx = _zip_read(zf, 'xl/_rels/workbook.xml.rels', notes)
    try:
        rxroot = ET.fromstring(rx)
        for rel in rxroot.iter(_PR + 'Relationship'):
            rid = rel.get('Id')
            tgt = rel.get('Target') or ''
            if not rid:
                continue
            if tgt.startswith('/'):
                tgt = tgt.lstrip('/')
            elif not tgt.startswith('xl/'):
                tgt = 'xl/' + tgt.lstrip('./')
            rels[rid] = tgt
    except Exception:
        rels = {}
    out = []
    names = [n for n in zf.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml$', n)]
    names.sort(key=lambda n: int(re.search(r'(\d+)\.xml$', n).group(1)))
    idx = 0
    for sheet in root.iter(_S + 'sheet'):
        name = sheet.get('name') or ('Sheet%d' % (idx + 1))
        rid = sheet.get(_R + 'id')
        path = rels.get(rid or '')
        if path not in names:
            path = names[idx] if idx < len(names) else None
        if path:
            out.append((name, path))
            idx += 1
    if not out:
        out = [('Sheet%d' % (i + 1), n) for i, n in enumerate(names)]
    return out


def _col_index(ref):
    """'BC12' -> 54（0 基列号）"""
    n = 0
    for ch in ref:
        if 'A' <= ch <= 'Z':
            n = n * 26 + (ord(ch) - 64)
        elif 'a' <= ch <= 'z':
            n = n * 26 + (ord(ch) - 96)
        else:
            break
    return max(0, n - 1)


def _xlsx_cell_value(c, sst):
    t = c.get('t') or ''
    if t == 'inlineStr':
        return ''.join((x.text or '') for x in c.iter(_S + 't'))
    v = c.find(_S + 'v')
    raw = (v.text if v is not None else '') or ''
    if t == 's':
        try:
            return sst[int(raw)]
        except Exception:
            return ''
    if t == 'b':
        return 'TRUE' if raw.strip() == '1' else 'FALSE'
    return raw


def _extract_xlsx(data, limit):
    zf = _open_zip(data)
    if zf is None:
        return _finish('', 'unsupported', '无法打开 xlsx（不是有效的 Excel 文件）',
                       limit=limit)
    notes = []
    sst = _xlsx_shared_strings(zf, notes)
    sheets = _xlsx_sheets(zf, notes)
    if not sheets:
        return _finish('', 'unsupported',
                       _join_note('xlsx 里找不到工作表', *notes), limit=limit)
    out = []
    for name, path in sheets:
        blob = _zip_read(zf, path, notes)
        if not blob:
            continue
        try:
            root = ET.fromstring(blob)
        except Exception:
            notes.append('工作表 %s 解析失败' % name)
            continue
        data_el = root.find(_S + 'sheetData')
        rows = []
        total_rows = 0
        max_col = 0
        if data_el is not None:
            for row in data_el.findall(_S + 'row'):
                total_rows += 1
                cells = {}
                for c in row.findall(_S + 'c'):
                    ref = c.get('r') or ''
                    ci = _col_index(ref) if ref else len(cells)
                    cells[ci] = _xlsx_cell_value(c, sst)
                    if ci + 1 > max_col:
                        max_col = ci + 1
                if cells:
                    width = max(cells) + 1
                    rows.append([cells.get(i, '') for i in range(width)])
        out.append('## 工作表：%s' % name)
        if not rows:
            out.append('（空工作表）')
            out.append('')
            continue
        if total_rows > SHEET_MAX_ROWS:
            notes.append('工作表 %s 共 %d 行，已截断为前 %d 行'
                         % (name, total_rows, SHEET_MAX_ROWS))
            rows = rows[:SHEET_MAX_ROWS]
        if max_col > SHEET_MAX_COLS:
            notes.append('工作表 %s 列数超过 %d，已截断' % (name, SHEET_MAX_COLS))
            rows = [r[:SHEET_MAX_COLS] for r in rows]
        out.extend(_md_table(rows))
        out.append('')
    text = '\n'.join(out)
    if not text.strip():
        return _finish('', 'empty', _join_note('xlsx 里没有可提取的内容', *notes),
                       limit=limit)
    return _finish(text, 'ok', _join_note(*notes), limit=limit)


# ---------------------------------------------------------------- pptx

_A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'


def _pptx_slide_text(root):
    paras = []
    for p in root.iter(_A + 'p'):
        buf = []
        for node in p.iter():
            if node.tag == _A + 't':
                buf.append(node.text or '')
            elif node.tag == _A + 'br':
                buf.append('\n')
        s = ''.join(buf)
        for ln in s.split('\n'):
            ln = ' '.join(ln.split())
            if ln:
                paras.append(ln)
    return paras


def _extract_pptx(data, limit):
    zf = _open_zip(data)
    if zf is None:
        return _finish('', 'unsupported', '无法打开 pptx（不是有效的 PowerPoint 文件）',
                       limit=limit)
    names = []
    for n in zf.namelist():
        m = re.match(r'ppt/slides/slide(\d+)\.xml$', n)
        if m:
            names.append((int(m.group(1)), n))
    names.sort()
    if not names:
        return _finish('', 'unsupported', 'pptx 里找不到幻灯片', limit=limit)
    out = []
    notes = []
    count = 0
    for num, path in names[:PDF_MAX_PAGES]:
        blob = _zip_read(zf, path, notes)
        if not blob:
            continue
        try:
            root = ET.fromstring(blob)
        except Exception:
            continue
        count += 1
        out.append('## 第 %d 张幻灯片' % num)
        paras = _pptx_slide_text(root)
        # 备注页（可选）：pptx/notesSlides/notesSlideN.xml 与 slide 序号不一定对齐，略过
        out.extend(paras if paras else ['（无文字）'])
        out.append('')
    if not count:
        return _finish('', 'empty', _join_note('pptx 里没有可提取的文字', *notes),
                       limit=limit)
    text = '\n'.join(out)
    return _finish(text, 'ok', _join_note(*notes), pages=count, limit=limit)


# ================================================================ PDF 引擎
#
# 结构：_Lexer（PDF 词法）→ _Pdf（对象扫描 / ObjStm / 流解码 / 页树）
#       → _PdfFont（ToUnicode / 编码）→ 内容流解释器（Tj/TJ/Td/Tm…）
# 不追求严格合规，只求能把真实导出件里的文字按阅读顺序取出来。

class _PdfError(Exception):
    pass


class _Name(str):
    """PDF 名字对象（/Foo）"""
    __slots__ = ()


class _Op(str):
    """PDF 操作符 / 关键字"""
    __slots__ = ()


class _Ref(object):
    """间接引用 N G R"""
    __slots__ = ('num',)

    def __init__(self, num):
        self.num = num


class _EofType(object):
    __slots__ = ()

    def __repr__(self):
        return '<EOF>'


_EOF = _EofType()

_WSB = b'\x00\t\n\x0c\r '
_DELIM = b'()<>[]{}/%'
_NUM_RE = re.compile(rb'[+-]?(?:\d+\.?\d*|\.\d+)')
_OBJ_RE = re.compile(rb'(\d{1,9})\s+(\d{1,5})\s+obj\b')


class _Lexer(object):
    """PDF 词法：一次读一个值（dict/list/string/name/number）或一个操作符。"""

    def __init__(self, data, pos=0):
        self.data = data
        self.pos = pos
        self.n = len(data)

    def skip(self):
        d, n = self.data, self.n
        p = self.pos
        while p < n:
            c = d[p]
            if c in _WSB:
                p += 1
            elif c == 0x25:  # '%' 注释
                while p < n and d[p] not in b'\r\n':
                    p += 1
            else:
                break
        self.pos = p

    def next(self):
        self.skip()
        d, n, p = self.data, self.n, self.pos
        if p >= n:
            return _EOF
        c = d[p]
        if c == 0x2F:                      # '/'
            return self._read_name()
        if c == 0x28:                      # '('
            return self._read_literal()
        if c == 0x3C:                      # '<'
            if d[p + 1:p + 2] == b'<':
                self.pos = p + 2
                return self._read_dict()
            return self._read_hex()
        if c == 0x5B:                      # '['
            self.pos = p + 1
            return self._read_array()
        if c in b'+-.0123456789':
            m = _NUM_RE.match(d, p)
            if m:
                self.pos = m.end()
                s = m.group(0)
                try:
                    return float(s) if b'.' in s else int(s)
                except ValueError:
                    return 0
        if c == 0x3E:                      # '>'
            if d[p + 1:p + 2] == b'>':
                self.pos = p + 2
                return _Op('>>')
            self.pos = p + 1
            return _Op('>')
        if c in b'{}]':
            self.pos = p + 1
            return _Op(chr(c))
        # 普通关键字
        q = p
        while q < n and d[q] not in _WSB and d[q] not in _DELIM:
            q += 1
        if q == p:
            self.pos = p + 1
            return _Op(chr(c))
        self.pos = q
        word = d[p:q].decode('latin-1')
        if word == 'true':
            return True
        if word == 'false':
            return False
        if word == 'null':
            return None
        return _Op(word)

    # -- 内部
    def _read_name(self):
        d, n = self.data, self.n
        p = self.pos + 1
        q = p
        while q < n and d[q] not in _WSB and d[q] not in _DELIM:
            q += 1
        raw = d[p:q]
        self.pos = q
        if b'#' in raw:
            buf = bytearray()
            i = 0
            while i < len(raw):
                if raw[i] == 0x23 and i + 2 < len(raw) + 1:
                    try:
                        buf.append(int(raw[i + 1:i + 3], 16))
                        i += 3
                        continue
                    except ValueError:
                        pass
                buf.append(raw[i])
                i += 1
            raw = bytes(buf)
        return _Name(raw.decode('latin-1'))

    def _read_literal(self):
        d, n = self.data, self.n
        p = self.pos + 1
        out = bytearray()
        depth = 1
        while p < n:
            c = d[p]
            if c == 0x5C:                  # '\\'
                p += 1
                if p >= n:
                    break
                e = d[p]
                if e in b'nrtbf':
                    out.append({0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12}[e])
                    p += 1
                elif 0x30 <= e <= 0x37:
                    oct_s = d[p:p + 3]
                    val = 0
                    used = 0
                    for ch in oct_s:
                        if 0x30 <= ch <= 0x37 and used < 3:
                            val = val * 8 + (ch - 0x30)
                            used += 1
                        else:
                            break
                    out.append(val & 0xFF)
                    p += used
                elif e in b'\r\n':
                    if e == 13 and d[p + 1:p + 2] == b'\n':
                        p += 2
                    else:
                        p += 1
                else:
                    out.append(e)
                    p += 1
                continue
            if c == 0x28:
                depth += 1
                out.append(c)
                p += 1
                continue
            if c == 0x29:
                depth -= 1
                if depth == 0:
                    p += 1
                    break
                out.append(c)
                p += 1
                continue
            out.append(c)
            p += 1
        self.pos = p
        return bytes(out)

    def _read_hex(self):
        d, n = self.data, self.n
        p = self.pos + 1
        q = d.find(b'>', p)
        if q < 0:
            q = n
        raw = bytes(x for x in d[p:q] if x not in _WSB)
        self.pos = min(q + 1, n)
        if len(raw) % 2:
            raw += b'0'
        try:
            return bytes.fromhex(raw.decode('latin-1'))
        except Exception:
            return b''

    def _read_array(self):
        out = []
        while True:
            v = self.parse()
            if v is _EOF:
                break
            if isinstance(v, _Op):
                if v == ']':
                    break
                continue
            out.append(v)
        return out

    def _read_dict(self):
        out = {}
        while True:
            k = self.next()
            if k is _EOF:
                break
            if isinstance(k, _Op):
                if k == '>>':
                    break
                continue
            if not isinstance(k, _Name):
                continue
            v = self.parse()
            if v is _EOF:
                break
            out[str(k)] = v
        return out

    def parse(self):
        """读一个完整对象，数字后面跟 N G R 就折成引用。"""
        obj = self.next()
        if obj is _EOF or isinstance(obj, _Op) or isinstance(obj, bool):
            return obj
        if isinstance(obj, (int, float)):
            save = self.pos
            a = self.next()
            if isinstance(a, int) and not isinstance(a, bool):
                b = self.next()
                if isinstance(b, _Op) and b == 'R':
                    return _Ref(int(obj))
            self.pos = save
        return obj


# -- 过滤器 ----------------------------------------------------------

def _ascii_hex(data):
    end = data.find(b'>')
    if end >= 0:
        data = data[:end]
    raw = bytes(ch for ch in data if ch not in _WSB)
    if len(raw) % 2:
        raw += b'0'
    try:
        return bytes.fromhex(raw.decode('latin-1'))
    except Exception:
        return b''


def _ascii85(data):
    s = bytes(ch for ch in data if ch not in _WSB)
    if s.startswith(b'<~'):
        s = s[2:]
    end = s.find(b'~>')
    if end >= 0:
        s = s[:end]
    try:
        return base64.a85decode(s, adobe=False)
    except Exception:
        return b''


def _run_length(data):
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        ln = data[i]
        i += 1
        if ln == 128:
            break
        if ln < 128:
            out.extend(data[i:i + ln + 1])
            i += ln + 1
        else:
            if i < n:
                out.extend(bytes([data[i]]) * (257 - ln))
            i += 1
        if len(out) > PDF_MAX_STREAM:
            break
    return bytes(out)


def _lzw_decode(data):
    """LZWDecode（EarlyChange=1），够用就好。"""
    out = bytearray()
    table = [bytes([i]) for i in range(256)] + [b'', b'']
    bits = 9
    buf = 0
    nbits = 0
    prev = None
    for byte in data:
        buf = (buf << 8) | byte
        nbits += 8
        while nbits >= bits:
            nbits -= bits
            code = (buf >> nbits) & ((1 << bits) - 1)
            if code == 256:
                del table[258:]
                bits = 9
                prev = None
                continue
            if code == 257:
                return bytes(out)
            if prev is None:
                entry = table[code] if code < len(table) else b''
            elif code < len(table):
                entry = table[code]
                if len(table) < 4096:
                    table.append(prev + entry[:1])
            else:
                entry = prev + prev[:1]
                if len(table) < 4096:
                    table.append(entry)
            out.extend(entry)
            if len(out) > PDF_MAX_STREAM:
                return bytes(out)
            prev = entry
            while len(table) + 1 >= (1 << bits) and bits < 12:
                bits += 1
    return bytes(out)


# -- 编码表 ----------------------------------------------------------

_WIN_ANSI = {}
for _c in range(0x20, 0x100):
    try:
        _WIN_ANSI[_c] = bytes([_c]).decode('cp1252')
    except Exception:
        _WIN_ANSI[_c] = ''

_MAC_ROMAN = {}
for _c in range(0x20, 0x100):
    try:
        _MAC_ROMAN[_c] = bytes([_c]).decode('mac_roman')
    except Exception:
        _MAC_ROMAN[_c] = ''

_STANDARD = {}
for _c in range(0x20, 0x7F):
    _STANDARD[_c] = chr(_c)
_STANDARD.update({
    0xA1: '\u00a1', 0xA2: '\u00a2', 0xA3: '\u00a3', 0xA4: '\u2044',
    0xA5: '\u00a5', 0xA6: '\u0192', 0xA7: '\u00a7', 0xA8: '\u00a4',
    0xA9: "'", 0xAA: '\u201c', 0xAB: '\u00ab', 0xAC: '\u2039',
    0xAD: '\u203a', 0xAE: 'fi', 0xAF: 'fl', 0xB1: '\u2013',
    0xB2: '\u2020', 0xB3: '\u2021', 0xB4: '\u00b7', 0xB6: '\u00b6',
    0xB7: '\u2022', 0xB8: '\u201a', 0xB9: '\u201e', 0xBA: '\u201d',
    0xBB: '\u00bb', 0xBC: '\u2026', 0xBD: '\u2030', 0xBF: '\u00bf',
    0xC1: '`', 0xC2: '\u00b4', 0xC3: '\u02c6', 0xC4: '\u02dc',
    0xC5: '\u00af', 0xC6: '\u02d8', 0xC7: '\u02d9', 0xC8: '\u00a8',
    0xCA: '\u02da', 0xCB: '\u00b8', 0xCD: '\u02dd', 0xCE: '\u02db',
    0xCF: '\u02c7', 0xD0: '\u2014', 0xE1: '\u00c6', 0xE3: '\u00aa',
    0xE8: '\u0141', 0xE9: '\u00d8', 0xEA: '\u0152', 0xEB: '\u00ba',
    0xF1: '\u00e6', 0xF5: '\u0131', 0xF8: '\u0142', 0xF9: '\u00f8',
    0xFA: '\u0153', 0xFB: '\u00df',
})

# 字形名 → Unicode：ASCII + 常用标点 + Latin-1
_AGL_NAMES = {
    'space': ' ', 'exclam': '!', 'quotedbl': '"', 'numbersign': '#',
    'dollar': '$', 'percent': '%', 'ampersand': '&', 'quotesingle': "'",
    'parenleft': '(', 'parenright': ')', 'asterisk': '*', 'plus': '+',
    'comma': ',', 'hyphen': '-', 'period': '.', 'slash': '/',
    'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'four': '4',
    'five': '5', 'six': '6', 'seven': '7', 'eight': '8', 'nine': '9',
    'colon': ':', 'semicolon': ';', 'less': '<', 'equal': '=',
    'greater': '>', 'question': '?', 'at': '@', 'bracketleft': '[',
    'backslash': '\\', 'bracketright': ']', 'asciicircum': '^',
    'underscore': '_', 'grave': '`', 'braceleft': '{', 'bar': '|',
    'braceright': '}', 'asciitilde': '~',
    'exclamdown': '\u00a1', 'cent': '\u00a2', 'sterling': '\u00a3',
    'fraction': '\u2044', 'yen': '\u00a5', 'florin': '\u0192',
    'section': '\u00a7', 'currency': '\u00a4', 'quotedblleft': '\u201c',
    'guillemotleft': '\u00ab', 'guilsinglleft': '\u2039',
    'guilsinglright': '\u203a', 'fi': 'fi', 'fl': 'fl', 'ff': 'ff',
    'ffi': 'ffi', 'ffl': 'ffl', 'endash': '\u2013', 'dagger': '\u2020',
    'daggerdbl': '\u2021', 'periodcentered': '\u00b7', 'middot': '\u00b7',
    'paragraph': '\u00b6', 'bullet': '\u2022', 'quotesinglbase': '\u201a',
    'quotedblbase': '\u201e', 'quotedblright': '\u201d',
    'guillemotright': '\u00bb', 'ellipsis': '\u2026',
    'perthousand': '\u2030', 'questiondown': '\u00bf', 'acute': '\u00b4',
    'circumflex': '\u02c6', 'tilde': '\u02dc', 'macron': '\u00af',
    'breve': '\u02d8', 'dotaccent': '\u02d9', 'dieresis': '\u00a8',
    'ring': '\u02da', 'cedilla': '\u00b8', 'hungarumlaut': '\u02dd',
    'ogonek': '\u02db', 'caron': '\u02c7', 'emdash': '\u2014',
    'AE': '\u00c6', 'ordfeminine': '\u00aa', 'Lslash': '\u0141',
    'Oslash': '\u00d8', 'OE': '\u0152', 'ordmasculine': '\u00ba',
    'ae': '\u00e6', 'dotlessi': '\u0131', 'lslash': '\u0142',
    'oslash': '\u00f8', 'oe': '\u0153', 'germandbls': '\u00df',
    'copyright': '\u00a9', 'registered': '\u00ae', 'trademark': '\u2122',
    'degree': '\u00b0', 'plusminus': '\u00b1', 'multiply': '\u00d7',
    'divide': '\u00f7', 'mu': '\u00b5', 'Euro': '\u20ac',
    'nbspace': '\u00a0', 'nonbreakingspace': '\u00a0',
    'quoteleft': '\u2018', 'quoteright': '\u2019', 'minus': '\u2212',
    'onesuperior': '\u00b9', 'twosuperior': '\u00b2',
    'threesuperior': '\u00b3', 'onequarter': '\u00bc',
    'onehalf': '\u00bd', 'threequarters': '\u00be',
    'brokenbar': '\u00a6', 'logicalnot': '\u00ac', 'sfthyphen': '\u00ad',
    'Eth': '\u00d0', 'eth': '\u00f0', 'Thorn': '\u00de', 'thorn': '\u00fe',
    'Yacute': '\u00dd', 'yacute': '\u00fd', 'Ydieresis': '\u0178',
    'Scaron': '\u0160', 'scaron': '\u0161', 'Zcaron': '\u017d',
    'zcaron': '\u017e', 'florin2': '\u0192',
}
for _i in range(26):
    _AGL_NAMES[chr(65 + _i)] = chr(65 + _i)
    _AGL_NAMES[chr(97 + _i)] = chr(97 + _i)

_ACCENT_NAMES = (
    'Aacute:00C1 aacute:00E1 Agrave:00C0 agrave:00E0 Acircumflex:00C2 '
    'acircumflex:00E2 Atilde:00C3 atilde:00E3 Adieresis:00C4 adieresis:00E4 '
    'Aring:00C5 aring:00E5 Acedilla:00C7 acedilla:00E7 Eacute:00C9 '
    'eacute:00E9 Egrave:00C8 egrave:00E8 Ecircumflex:00CA ecircumflex:00EA '
    'Edieresis:00CB edieresis:00EB Iacute:00CD iacute:00ED Igrave:00CC '
    'igrave:00EC Icircumflex:00CE icircumflex:00EE Idieresis:00CF '
    'idieresis:00EF Ntilde:00D1 ntilde:00F1 Oacute:00D3 oacute:00F3 '
    'Ograve:00D2 ograve:00F2 Ocircumflex:00D4 ocircumflex:00F4 '
    'Otilde:00D5 otilde:00F5 Odieresis:00D6 odieresis:00F6 '
    'Uacute:00DA uacute:00FA Ugrave:00D9 ugrave:00F9 Ucircumflex:00DB '
    'ucircumflex:00FB Udieresis:00DC udieresis:00FC germandbls2:00DF '
    'Ccedilla:00C7 ccedilla:00E7 Ntilde2:00D1 ntilde2:00F1'
)
for _item in _ACCENT_NAMES.split():
    _nm, _cp = _item.split(':')
    _AGL_NAMES.setdefault(_nm, chr(int(_cp, 16)))


def _glyph_to_unicode(name):
    """字形名 → 字符串。支持 uniXXXX / uXXXXX / 常见 AGL 名。"""
    if not name:
        return ''
    if '.' in name:
        name = name.split('.', 1)[0]
    if name in _AGL_NAMES:
        return _AGL_NAMES[name]
    if name.startswith('uni') and len(name) >= 7:
        body = name[3:]
        out = []
        for i in range(0, len(body) - 3, 4):
            chunk = body[i:i + 4]
            try:
                out.append(chr(int(chunk, 16)))
            except ValueError:
                return ''
        if out:
            return ''.join(out)
    if name.startswith('u') and 5 <= len(name) <= 7:
        try:
            return chr(int(name[1:], 16))
        except ValueError:
            return ''
    return ''


def _hex_to_text(h):
    """CMap 里的目标串：偶数长度按 UTF-16BE，否则 latin-1。"""
    try:
        raw = bytes.fromhex(''.join(h.split()))
    except ValueError:
        return ''
    if not raw:
        return ''
    if len(raw) % 2 == 0:
        try:
            return raw.decode('utf-16-be')
        except UnicodeDecodeError:
            pass
    return raw.decode('latin-1', 'replace')


_CMAP_ESC = {'n': '\n', 'r': '\r', 't': '\t', 'b': '\b', 'f': '\f',
             '(': '(', ')': ')', '\\': '\\'}


def _cmap_literal(s):
    out = []
    i, n = 0, len(s)
    while i < n:
        if s[i] == '\\' and i + 1 < n:
            out.append(_CMAP_ESC.get(s[i + 1], s[i + 1]))
            i += 2
        else:
            out.append(s[i])
            i += 1
    return ''.join(out)


def _parse_cmap(text):
    """解析 ToUnicode CMap 的 bfchar / bfrange，返回 {code: 字符}。"""
    out = {}
    for block in re.findall(r'beginbfchar(.*?)endbfchar', text, re.S):
        pat = re.compile(r'<\s*([0-9A-Fa-f]+)\s*>\s*(<[^>]*>|\((?:\\.|[^\\)])*\))')
        for m in pat.finditer(block):
            try:
                code = int(m.group(1), 16)
            except ValueError:
                continue
            dst = m.group(2)
            if dst.startswith('<'):
                ch = _hex_to_text(dst[1:-1])
            else:
                ch = _cmap_literal(dst[1:-1])
            if ch:
                out[code] = ch
    for block in re.findall(r'beginbfrange(.*?)endbfrange', text, re.S):
        pat = re.compile(
            r'<\s*([0-9A-Fa-f]+)\s*>\s*<\s*([0-9A-Fa-f]+)\s*>\s*'
            r'(<[^>]*>|\[[^\]]*\])', re.S)
        for m in pat.finditer(block):
            try:
                lo = int(m.group(1), 16)
                hi = int(m.group(2), 16)
            except ValueError:
                continue
            if hi < lo or hi - lo > 65535:
                continue
            dst = m.group(3)
            if dst.startswith('['):
                items = re.findall(r'<([0-9A-Fa-f\s]*)>', dst)
                for k, item in enumerate(items):
                    ch = _hex_to_text(item)
                    if ch:
                        out[lo + k] = ch
                continue
            base = _hex_to_text(dst[1:-1])
            if not base:
                continue
            units = [ord(ch) for ch in base]
            for k in range(hi - lo + 1):
                if not units:
                    break
                u = list(units)
                u[-1] = units[-1] + k
                try:
                    ch = ''.join(chr(x) for x in u if 0 <= x <= 0x10FFFF)
                except ValueError:
                    continue
                if ch:
                    out[lo + k] = ch
    return out


# -- 字体 ------------------------------------------------------------

class _PdfFont(object):
    """一个 PDF 字体的解码器：Type0 双字节 + ToUnicode；简单字体走编码表。"""

    def __init__(self):
        self.two_byte = False
        self.cmap = {}
        self.codes = {}
        self.ucs2 = False
        self.missing = 0
        self.name = ''

    def decode(self, data):
        if not data:
            return ''
        out = []
        if self.two_byte:
            high = None
            for i in range(0, len(data) - 1, 2):
                code = (data[i] << 8) | data[i + 1]
                ch = self.cmap.get(code)
                if ch is None:
                    ch = self.codes.get(code)
                if ch is None and self.ucs2:
                    ch = chr(code) if code >= 0x20 else ''
                if ch is None:
                    ch = ''
                if 0xD800 <= code <= 0xDBFF:
                    high = code
                    continue
                if high is not None and 0xDC00 <= code <= 0xDFFF:
                    try:
                        ch = chr(0x10000 + ((high - 0xD800) << 10) + (code - 0xDC00))
                    except ValueError:
                        ch = ''
                    high = None
                if not ch:
                    self.missing += 1
                out.append(ch)
            if len(data) % 2:
                self.missing += 1
        else:
            for b in data:
                ch = self.cmap.get(b)
                if ch is None:
                    ch = self.codes.get(b)
                if ch is None:
                    ch = ''
                if not ch:
                    self.missing += 1
                out.append(ch)
        return ''.join(out)


def _simple_encoding(pdf, fd, enc):
    base = ''
    diffs = None
    if isinstance(enc, _Name):
        base = str(enc)
    elif isinstance(enc, dict):
        b = enc.get('BaseEncoding')
        if isinstance(b, _Name):
            base = str(b)
        d = pdf.resolve(enc.get('Differences'))
        if isinstance(d, list):
            diffs = d
    if base == 'MacRomanEncoding':
        table = _MAC_ROMAN
    elif base == 'StandardEncoding':
        table = _STANDARD
    else:
        table = _WIN_ANSI
    codes = dict(table)
    if diffs:
        code = 0
        for item in diffs:
            if isinstance(item, (int, float)) and not isinstance(item, bool):
                code = int(item)
            elif isinstance(item, _Name):
                ch = _glyph_to_unicode(str(item))
                if ch:
                    codes[code] = ch
                code += 1
    return codes


def _load_font(pdf, fd):
    f = _PdfFont()
    if not isinstance(fd, dict):
        return f
    f.name = str(fd.get('BaseFont') or '')
    subtype = str(fd.get('Subtype') or '')
    f.two_byte = subtype == 'Type0'
    tu = fd.get('ToUnicode')
    if tu is not None:
        # stream_of 已经把流解压好了，这里不能再 decode 一次
        _sd, raw = pdf.stream_of(tu)
        if raw:
            try:
                f.cmap = _parse_cmap(raw.decode('latin-1', 'replace'))
            except Exception:
                f.cmap = {}
    enc = fd.get('Encoding')
    if f.two_byte:
        ename = str(enc) if isinstance(enc, _Name) else ''
        up = ename.upper()
        if 'UCS2' in up or 'UTF16' in up:
            f.ucs2 = True
    else:
        f.codes = _simple_encoding(pdf, fd, enc)
    return f


# -- 文档 ------------------------------------------------------------

class _Pdf(object):
    """极简 PDF 文档：扫描对象 + 展开对象流 + 解码流 + 走页树。"""

    def __init__(self, data):
        self.data = data
        self.n = len(data)
        self._offsets = {}
        self._cache = {}
        self._compressed = {}
        self._stream_cache = {}
        self._font_cache = {}
        self._scan()
        self._expand_objstm()

    # 对象表
    def _scan(self):
        for m in _OBJ_RE.finditer(self.data):
            num = int(m.group(1))
            self._offsets.setdefault(num, []).append(m.start())

    def _expand_objstm(self):
        """把 /Type/ObjStm 里的对象拆出来（真实导出件常用）。"""
        seen = set()
        for m in re.finditer(rb'/Type\s*/ObjStm', self.data):
            pos = self._obj_before(m.start())
            if pos is None or pos in seen:
                continue
            seen.add(pos)
            try:
                _num, sd, raw = self._read_indirect(pos)
            except Exception:
                continue
            if not isinstance(sd, dict) or raw is None:
                continue
            try:
                self._expand_one(sd, raw)
            except Exception:
                continue

    def _expand_one(self, sd, raw):
        data = self.decode_stream(sd, raw)
        if not data:
            return
        try:
            n = int(sd.get('N') or 0)
            first = int(sd.get('First') or 0)
        except Exception:
            return
        if n <= 0 or first < 0:
            return
        lex = _Lexer(data, 0)
        pairs = []
        for _ in range(min(n, 100000)):
            a = lex.parse()
            b = lex.parse()
            if not isinstance(a, int) or not isinstance(b, int):
                break
            pairs.append((a, b))
        for num, off in pairs:
            start = first + off
            if start >= len(data):
                continue
            try:
                self._compressed[num] = _Lexer(data, start).parse()
            except Exception:
                continue

    def _obj_before(self, pos):
        """找 pos 之前最近的一个 'N G obj' 起点。"""
        lo = max(0, pos - 200000)
        last = None
        for m in _OBJ_RE.finditer(self.data, lo, pos):
            last = m.start()
        return last

    def _read_indirect(self, pos):
        lex = _Lexer(self.data, pos)
        num = lex.next()
        gen = lex.next()
        kw = lex.next()
        if not isinstance(num, int) or not isinstance(kw, _Op) or kw != 'obj':
            raise _PdfError('not an indirect object')
        obj = lex.parse()
        stream = None
        if isinstance(obj, dict):
            lex.skip()
            if self.data.startswith(b'stream', lex.pos):
                stream = self._raw(lex.pos + 6, obj)
        return num, obj, stream

    def _raw(self, p, sd):
        d = self.data
        if d[p:p + 2] == b'\r\n':
            p += 2
        elif d[p:p + 1] in (b'\r', b'\n'):
            p += 1
        length = sd.get('Length')
        end = None
        if isinstance(length, int) and not isinstance(length, bool):
            if 0 <= length <= self.n - p:
                tail = d[p + length:p + length + 32]
                if re.match(rb'\s*endstream', tail):
                    end = p + length
        if end is None:
            e = d.find(b'endstream', p)
            if e < 0:
                e = self.n
            end = e
            if d[end - 2:end] == b'\r\n':
                end -= 2
            elif d[end - 1:end] in (b'\r', b'\n'):
                end -= 1
        return d[p:max(p, end)]

    # 解析
    def resolve(self, obj):
        if not isinstance(obj, _Ref):
            return obj
        num = obj.num
        if num in self._cache:
            return self._cache[num]
        val = None
        if num in self._compressed:
            val = self._compressed[num]
        else:
            for pos in reversed(self._offsets.get(num, ())):
                try:
                    _n, o, _s = self._read_indirect(pos)
                except Exception:
                    continue
                if isinstance(o, (dict, list)):
                    val = o
                    break
                if val is None:
                    val = o
        self._cache[num] = val
        return val

    def stream_of(self, obj):
        """返回 (流字典, 解压后的字节)。"""
        if not isinstance(obj, _Ref):
            return None, b''
        num = obj.num
        if num in self._stream_cache:
            return self._stream_cache[num]
        result = (None, b'')
        for pos in reversed(self._offsets.get(num, ())):
            try:
                _n, o, s = self._read_indirect(pos)
            except Exception:
                continue
            if isinstance(o, dict) and s is not None:
                result = (o, self.decode_stream(o, s))
                break
        self._stream_cache[num] = result
        return result

    def decode_stream(self, sd, raw):
        if not isinstance(sd, dict):
            return b''
        filters = sd.get('Filter')
        if isinstance(filters, _Name):
            filters = [filters]
        if not isinstance(filters, list):
            filters = []
        data = raw
        for f in filters:
            name = str(self.resolve(f) or '')
            data = self._apply(name, data)
            if not data:
                return b''
        return data

    def _apply(self, name, data):
        name = name.lstrip('/')
        try:
            if name in ('FlateDecode', 'Fl'):
                return self._inflate(data)
            if name in ('ASCIIHexDecode', 'AHx'):
                return _ascii_hex(data)
            if name in ('ASCII85Decode', 'A85'):
                return _ascii85(data)
            if name in ('RunLengthDecode', 'RL'):
                return _run_length(data)
            if name in ('LZWDecode', 'LZW'):
                return _lzw_decode(data)
        except Exception:
            return b''
        return b''

    def _inflate(self, data):
        if not data:
            return b''
        for wbits in (15, -15, 47):
            try:
                d = zlib.decompressobj(wbits)
                out = d.decompress(data, PDF_MAX_STREAM)
                if out:
                    return out
            except Exception:
                continue
        # 某些文件前面有脏字节，退几步再试
        for off in (1, 2, 4):
            try:
                d = zlib.decompressobj(15)
                out = d.decompress(data[off:], PDF_MAX_STREAM)
                if out:
                    return out
            except Exception:
                continue
        return b''

    # 结构
    def _trailers(self):
        out = []
        for m in re.finditer(rb'trailer', self.data):
            try:
                o = _Lexer(self.data, m.end()).parse()
            except Exception:
                continue
            if isinstance(o, dict):
                out.append(o)
        if out:
            return out
        # 交叉引用流型 PDF 没有 trailer 关键字
        for m in re.finditer(rb'/Type\s*/XRef', self.data):
            pos = self._obj_before(m.start())
            if pos is None:
                continue
            try:
                _n, o, _s = self._read_indirect(pos)
            except Exception:
                continue
            if isinstance(o, dict):
                out.append(o)
        return out

    def encrypted(self):
        for sd in self._trailers():
            if 'Encrypt' in sd:
                return True
        if not self._trailers():
            tail = self.data[-4096:]
            if b'/Encrypt' in tail:
                return True
        return False

    def catalog(self):
        for sd in self._trailers():
            obj = self.resolve(sd.get('Root'))
            if isinstance(obj, dict):
                return obj
        for num in sorted(self._offsets):
            o = self.resolve(_Ref(num))
            if isinstance(o, dict) and o.get('Type') == 'Catalog':
                return o
        return None

    def pages(self):
        """返回 [(页对象 dict, 生效的 Resources dict)]，按页树顺序。"""
        out = []
        seen = set()

        def walk(ref, inherited, depth):
            if len(out) >= PDF_MAX_PAGES or depth > 32:
                return
            key = ref.num if isinstance(ref, _Ref) else id(ref)
            if key in seen:
                return
            seen.add(key)
            obj = self.resolve(ref)
            if not isinstance(obj, dict):
                return
            res = obj.get('Resources', inherited)
            res = self.resolve(res) if res is not None else inherited
            kids = self.resolve(obj.get('Kids')) if 'Kids' in obj else None
            typ = obj.get('Type')
            if typ == 'Pages' or (isinstance(kids, list) and typ != 'Page'):
                for k in kids or []:
                    walk(k, res, depth + 1)
            else:
                out.append((obj, res if isinstance(res, dict) else {}))

        root = self.catalog() or {}
        walk(root.get('Pages'), None, 0)
        if not out:
            for num in sorted(self._offsets):
                o = self.resolve(_Ref(num))
                if isinstance(o, dict) and o.get('Type') == 'Page':
                    res = self.resolve(o.get('Resources')) or {}
                    out.append((o, res if isinstance(res, dict) else {}))
                if len(out) >= PDF_MAX_PAGES:
                    break
        return out[:PDF_MAX_PAGES]

    # 字体
    def fonts(self, resources):
        """资源字典里的 Font → {名字: _PdfFont}"""
        key = id(resources)
        cached = self._font_cache.get(key)
        if cached is not None:
            return cached
        table = {}
        fonts = self.resolve((resources or {}).get('Font'))
        if isinstance(fonts, dict):
            for name, ref in fonts.items():
                try:
                    fd = self.resolve(ref)
                    table[str(name)] = _load_font(self, fd)
                except Exception:
                    continue
        self._font_cache[key] = table
        return table

    # 正文
    def page_text(self, page, resources):
        sink = []
        contents = page.get('Contents')
        # /Contents 可能是单个流、流数组，或指向数组的引用
        resolved = self.resolve(contents)
        if isinstance(resolved, list):
            refs = resolved
        else:
            refs = [contents]
        for ref in refs:
            sd, data = self.stream_of(ref)
            if not data:
                continue
            try:
                self._run(data, resources, sink, 0)
            except Exception:
                continue
        return _pdf_lines(sink)


def _mmul(a, b):
    """PDF 矩阵乘法 a × b（先 a 后 b）。"""
    return (
        a[0] * b[0] + a[1] * b[2],
        a[0] * b[1] + a[1] * b[3],
        a[2] * b[0] + a[3] * b[2],
        a[2] * b[1] + a[3] * b[3],
        a[4] * b[0] + a[5] * b[2] + b[4],
        a[4] * b[1] + a[5] * b[3] + b[5],
    )


def _is_wide(ch):
    o = ord(ch)
    if o < 0x1100:
        return False
    if 0x1100 <= o <= 0x115F or 0x2E80 <= o <= 0xA4CF:
        return True
    if 0xAC00 <= o <= 0xD7A3 or 0xF900 <= o <= 0xFAFF:
        return True
    if 0xFE30 <= o <= 0xFE6F or 0xFF00 <= o <= 0xFF60:
        return True
    if 0xFFE0 <= o <= 0xFFE6 or 0x20000 <= o <= 0x3FFFD:
        return True
    return False


def _approx_width(s, size):
    w = 0.0
    for ch in s:
        w += 1.0 if _is_wide(ch) else 0.5
    return w * size


def _pdf_line_text(items):
    """把同一行的片段按 x 排好拼起来；间距特别大才补空格。"""
    items.sort(key=lambda it: it[0])
    parts = []
    prev_end = None
    for x, text, size in items:
        if not text:
            continue
        if prev_end is not None:
            gap = x - prev_end
            if gap > max(1.8 * size, 4.0):
                if parts and not parts[-1].endswith(' ') and not text.startswith(' '):
                    parts.append(' ')
        parts.append(text)
        prev_end = x + _approx_width(text, size)
    return ''.join(parts).strip()


def _pdf_lines(sink):
    """按纵坐标把片段归成行；行内按横坐标排序。"""
    lines = []
    for y, x, text, size in sink:
        if not text:
            continue
        placed = False
        for ln in lines[-8:]:
            if abs(ln['y'] - y) <= ln['tol']:
                ln['items'].append((x, text, size))
                placed = True
                break
        if not placed:
            lines.append({
                'y': y,
                'tol': max(1.0, 0.35 * size),
                'items': [(x, text, size)],
            })
    out = []
    for ln in lines:
        s = _pdf_line_text(ln['items'])
        if s:
            out.append(s)
    return '\n'.join(out)


# 内容流解释器（放进 _Pdf 的方法里，直接操作 sink）
def _pdf_run(self, data, resources, sink, depth):
    if depth > 8 or not data or len(data) > PDF_MAX_STREAM:
        return
    lex = _Lexer(data)
    ctm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    stack = []
    tm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    tlm = tm
    font = None
    size = 0.0
    leading = 0.0
    operands = []
    fonts = self.fonts(resources)
    while True:
        tok = lex.parse()
        if tok is _EOF:
            break
        if not isinstance(tok, _Op):
            operands.append(tok)
            continue
        op = str(tok)
        try:
            if op == 'q':
                stack.append(ctm)
            elif op == 'Q':
                if stack:
                    ctm = stack.pop()
            elif op == 'cm':
                if len(operands) >= 6:
                    ctm = _mmul(tuple(float(v) for v in operands[-6:]), ctm)
            elif op == 'BT':
                tm = tlm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
            elif op == 'Tf':
                if len(operands) >= 2:
                    font = fonts.get(str(operands[-2]))
                    size = float(operands[-1])
            elif op == 'Td':
                if len(operands) >= 2:
                    tlm = _mmul((1, 0, 0, 1, float(operands[-2]), float(operands[-1])), tlm)
                    tm = tlm
            elif op == 'TD':
                if len(operands) >= 2:
                    leading = -float(operands[-1])
                    tlm = _mmul((1, 0, 0, 1, float(operands[-2]), float(operands[-1])), tlm)
                    tm = tlm
            elif op == 'Tm':
                if len(operands) >= 6:
                    tm = tuple(float(v) for v in operands[-6:])
                    tlm = tm
            elif op == 'T*':
                tlm = _mmul((1, 0, 0, 1, 0, -leading), tlm)
                tm = tlm
            elif op == 'TL':
                if operands:
                    leading = float(operands[-1])
            elif op == 'Tj':
                if operands and isinstance(operands[-1], bytes):
                    _pdf_show(sink, font, size, tm, ctm, operands[-1])
            elif op == 'TJ':
                if operands and isinstance(operands[-1], list):
                    for item in operands[-1]:
                        if isinstance(item, bytes):
                            _pdf_show(sink, font, size, tm, ctm, item)
                        elif isinstance(item, (int, float)) and item < -100:
                            _pdf_space(sink, font, size, tm, ctm)
            elif op == "'":
                tlm = _mmul((1, 0, 0, 1, 0, -leading), tlm)
                tm = tlm
                if operands and isinstance(operands[-1], bytes):
                    _pdf_show(sink, font, size, tm, ctm, operands[-1])
            elif op == '"':
                if len(operands) >= 3:
                    tlm = _mmul((1, 0, 0, 1, 0, -leading), tlm)
                    tm = tlm
                    if isinstance(operands[-1], bytes):
                        _pdf_show(sink, font, size, tm, ctm, operands[-1])
            elif op == 'Do':
                if operands and isinstance(operands[-1], _Name):
                    self._pdf_form(operands[-1], resources, sink, depth)
            elif op == 'BI':
                _pdf_skip_inline_image(lex)
        except Exception:
            pass
        operands = []


def _pdf_show(sink, font, size, tm, ctm, raw):
    if font is None:
        return
    text = font.decode(raw)
    if not text:
        return
    x = tm[4] * ctm[0] + tm[5] * ctm[2] + ctm[4]
    y = tm[4] * ctm[1] + tm[5] * ctm[3] + ctm[5]
    fs = abs(size * tm[3] * ctm[3])
    if fs < 0.01:
        fs = abs(size * tm[1] * ctm[1])
    if fs < 0.01:
        fs = abs(size) or 10.0
    sink.append((y, x, text, fs))


def _pdf_space(sink, font, size, tm, ctm):
    x = tm[4] * ctm[0] + tm[5] * ctm[2] + ctm[4]
    y = tm[4] * ctm[1] + tm[5] * ctm[3] + ctm[5]
    fs = abs(size * tm[3] * ctm[3]) or 10.0
    sink.append((y, x, ' ', fs))


def _pdf_skip_inline_image(lex):
    data = lex.data
    idx = data.find(b'ID', lex.pos)
    if idx < 0:
        lex.pos = len(data)
        return
    j = idx + 2
    n = len(data)
    while j < n - 2:
        if data[j] in _WSB and data[j + 1:j + 3] == b'EI':
            lex.pos = j + 3
            return
        j += 1
    lex.pos = n


def _pdf_form(self, name, resources, sink, depth):
    """Form XObject 里的文字也要取（很多导出件把正文放在 XObject 里）。"""
    xobjs = self.resolve((resources or {}).get('XObject'))
    if not isinstance(xobjs, dict):
        return
    ref = xobjs.get(str(name))
    if ref is None:
        return
    sd, data = self.stream_of(ref)
    if not sd or not data:
        return
    if str(sd.get('Subtype') or '') != 'Form':
        return
    sub = self.resolve(sd.get('Resources'))
    self._run(data, sub if isinstance(sub, dict) else resources, sink, depth + 1)


_Pdf._run = _pdf_run
_Pdf._pdf_form = _pdf_form


# ---------------------------------------------------------------- PDF 入口

def _pdf_note(pages, missing, total):
    notes = []
    if pages:
        notes.append('共 %d 页' % pages)
    if total and missing > 20 and missing * 5 > total:
        notes.append('部分文字因字体缺少 ToUnicode 无法解码')
    return _join_note(*notes)


def _extract_pdf(data, limit):
    if not data[:1024].lstrip()[:5] == b'%PDF-':
        return _finish('', 'unsupported', '不是有效的 PDF 文件', limit=limit)
    try:
        pdf = _Pdf(data)
    except Exception:
        return _finish('', 'unsupported', 'PDF 结构无法解析', limit=limit)
    try:
        if pdf.encrypted():
            return _finish('', 'unsupported', 'PDF 有加密，无法解析', limit=limit)
        pages = pdf.pages()
    except Exception:
        return _finish('', 'unsupported', 'PDF 页树无法解析', limit=limit)
    if not pages:
        return _finish('', 'unsupported', 'PDF 里找不到页面', limit=limit)
    total_pages = len(pages)
    chunks = []
    chars = 0
    truncated = False
    for i, (page, res) in enumerate(pages):
        try:
            body = pdf.page_text(page, res)
        except Exception:
            body = ''
        block = '[第 %d 页]' % (i + 1)
        if body:
            block += '\n' + body
        chunks.append(block)
        chars += len(block) + 2
        if chars > limit:
            truncated = True
            break
    text = '\n\n'.join(chunks)
    missing = 0
    total = 0
    for f in pdf._font_cache.values():
        for fd in f.values():
            missing += fd.missing
    total = max(chars, 1)
    if not text.strip('[]0123456789第页 \n'):
        return _finish('', 'empty', 'PDF 里没有可提取的文字，可能是扫描件',
                       pages=total_pages, limit=limit)
    note = _pdf_note(total_pages, missing, total * 3)
    status = 'ok'
    if truncated:
        note = _join_note(note, '页数较多，已提前停止')
        status = 'partial'
    return _finish(text, status, note, pages=total_pages, limit=limit)


# ---------------------------------------------------------------- 图片 / 不支持

def _extract_image(name, data, limit):
    info = image_info(data)
    size = ''
    if info.get('width') and info.get('height'):
        size = '（%d×%d）' % (info['width'], info['height'])
    return _finish('', 'image', '图片已保存，等待识别%s' % size, limit=limit)


_UNSUPPORTED_NOTE = {
    '.doc': '旧版 .doc 无法直接解析，请另存为 .docx 后重新上传',
    '.xls': '旧版 .xls 无法直接解析，请另存为 .xlsx 后重新上传',
    '.ppt': '旧版 .ppt 无法直接解析，请另存为 .pptx 后重新上传',
    '.odt': 'ODF 文档暂不支持，请另存为 .docx 后重新上传',
    '.ods': 'ODF 表格暂不支持，请另存为 .xlsx 后重新上传',
    '.odp': 'ODF 演示暂不支持，请另存为 .pptx 后重新上传',
}


# ---------------------------------------------------------------- 总入口

def extract(name, data, limit=DEFAULT_LIMIT):
    """把文件内容转成纯文本。任何情况下都不抛异常。"""
    try:
        return _extract(name, data, limit)
    except MemoryError:
        return _result('', 'unsupported', '文件太大，内存不足，无法解析')
    except Exception as exc:
        return _result('', 'unsupported', '解析失败（%s）' % type(exc).__name__)


def _extract(name, data, limit=DEFAULT_LIMIT):
    if isinstance(data, str):
        data = data.encode('utf-8', 'replace')
    elif isinstance(data, bytearray):
        data = bytes(data)
    elif not isinstance(data, bytes):
        data = b''
    ext = _ext(name)
    if not data:
        return _finish('', 'empty', '文件是空的', limit=limit)

    if ext in IMAGE_EXTS:
        return _extract_image(name, data, limit)
    if ext == '.pdf':
        return _extract_pdf(data, limit)
    if ext == '.docx':
        return _extract_docx(data, limit)
    if ext == '.xlsx':
        return _extract_xlsx(data, limit)
    if ext == '.pptx':
        return _extract_pptx(data, limit)
    if ext == '.csv':
        return _extract_csv(data, limit, ',')
    if ext == '.tsv':
        return _extract_csv(data, limit, '\t')
    if ext in ('.html', '.htm'):
        return _extract_html(data, limit)
    if ext == '.json':
        return _extract_json(data, limit)
    if ext == '.rtf':
        return _extract_rtf(data, limit)
    if ext in TEXT_EXTS:
        return _extract_text(data, limit)
    if ext in _UNSUPPORTED_NOTE:
        return _finish('', 'unsupported', _UNSUPPORTED_NOTE[ext], limit=limit)
    if ext in DOC_EXTS:
        return _finish('', 'unsupported', '暂不支持的文件类型（%s）' % ext, limit=limit)
    if not ext:
        return _finish('', 'unsupported', '文件没有扩展名，无法判断格式', limit=limit)
    return _finish('', 'unsupported', '暂不支持的文件类型（%s）' % ext, limit=limit)


# ---------------------------------------------------------------- CLI

def _cli():
    import sys
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    if len(sys.argv) < 2:
        print('用法：python sourcetext.py <文件>')
        return 2
    path = sys.argv[1]
    try:
        with open(path, 'rb') as fh:
            blob = fh.read()
    except OSError as exc:
        print('读文件失败：%s' % exc)
        return 1
    res = extract(path, blob)
    print('status=%s pages=%d chars=%d encoding=%s truncated=%s'
          % (res['status'], res['pages'], len(res['text']),
             res['encoding'] or '-', res['truncated']))
    if res['note']:
        print('note=%s' % res['note'])
    print('-' * 40)
    print(res['text'][:2000])
    return 0


if __name__ == '__main__':
    raise SystemExit(_cli())
