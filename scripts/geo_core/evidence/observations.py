"""Read-only V3 adapter for legacy research IDs. Never creates project directories."""
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable
import json
import re
import uuid


class AmbiguousObservation(ValueError):
    """A historical run ID is not a unique observation selector."""


def new_observation_id() -> str:
    return 'obs-' + uuid.uuid4().hex


def legacy_key(project_id: str, platform: str, run_id: str) -> tuple[str, str, str]:
    if not all(isinstance(s, str) and s.strip() for s in (project_id, platform, run_id)):
        raise ValueError('Missing observation identity')
    return project_id, platform, run_id


def resolve_legacy(project_id: str, records: Iterable[dict], run_id: str,
                   platform: str | None = None) -> dict:
    """Caller supplies the already authorised rows for exactly one project."""
    rows = [row for row in records if row.get('id') == run_id
            and (platform is None or row.get('platform') == platform)]
    if not rows:
        raise KeyError('Unknown run')
    if len(rows) != 1:
        raise AmbiguousObservation('Supply platform or review conflicting records')
    legacy_key(project_id, rows[0].get('platform'), run_id)
    return rows[0]


def match_link(project_id: str, row: dict, aliases: dict) -> tuple[str, str, str]:
    """An extractor used model IDs while source rows used platform slugs."""
    key = legacy_key(project_id, row.get('platform'), row.get('runId'))
    matches = aliases.get(key, ())
    if len(matches) != 1:
        raise AmbiguousObservation('Unknown or ambiguous legacy link')
    return next(iter(matches))


def _rows(path: Path, counts: Counter):
    if not path.exists():
        return
    if path.is_symlink() or not path.is_file():
        counts['skipped_paths'] += 1
        return
    with path.open('rb') as stream:
        for line in stream:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (ValueError, UnicodeError):
                row = None
            if isinstance(row, dict):
                yield row
            else:
                counts['malformed_rows'] += 1


def _detail_matches(root: Path, row: dict) -> bool:
    slug, rid = row['platform'], row['id']
    if not all(re.fullmatch(r'[A-Za-z0-9_+.-]+', s) and s not in ('.', '..')
               for s in (slug, rid)):
        return False
    path = root / 'answers' / slug / (rid + '.json')
    try:
        if path.resolve() != path or not path.is_file():
            return False
        detail = json.loads(path.read_bytes())
    except (ValueError, OSError, RuntimeError):
        return False
    return (isinstance(detail, dict) and
            all(detail.get(k) == row.get(k) for k in
                ('id', 'platform', 'model', 'queryId', 'batchId', 'query')) and
            (not row.get('ok') or bool(detail.get('answer'))))


def inspect_projects(projects: Path) -> dict:
    """Aggregate counts only. IDs, paths, prompts, answers and URLs stay local."""
    if not projects.is_dir():
        raise ValueError('Project root is not a directory')
    stats = Counter({k: 0 for k in (
        'projects', 'queries', 'runs', 'ok', 'sources', 'recs', 'legacy_duplicates',
        'duplicate_groups', 'platform_duplicates', 'bad_details', 'invalid_keys',
        'malformed_rows', 'skipped_paths', 'unresolved_links', 'unresolved_support',
        'missing_query_refs', 'duplicate_queries', 'source_id_conflicts',
        'alias_matches', 'support_refs', 'wrong_query_links')})
    for project in projects.resolve().iterdir():
        if project.is_symlink():
            stats['skipped_paths'] += 1
            continue
        if not project.is_dir():
            continue
        stats['projects'] += 1
        root = project / '调研'
        if root.is_symlink():
            stats['skipped_paths'] += 1
            continue
        ids, keys, query_ids, sources = Counter(), Counter(), Counter(), Counter()
        aliases, run_queries = defaultdict(set), {}
        for q in _rows(root / 'queries.jsonl', stats):
            stats['queries'] += 1
            if not isinstance(q.get('id'), str) or not q['id']:
                stats['invalid_keys'] += 1
                continue
            query_ids[q['id']] += 1
        stats['duplicate_queries'] += sum(n-1 for n in query_ids.values())
        for r in _rows(root / 'runs.jsonl', stats):
            stats['runs'] += 1
            stats['ok'] += int(r.get('ok') is True)
            try:
                key = legacy_key(project.name, r.get('platform'), r.get('id'))
            except ValueError:
                stats['invalid_keys'] += 1
                continue
            keys[key] += 1
            aliases[key].add(key)
            if isinstance(r.get('model'), str) and r['model'].strip():
                aliases[legacy_key(project.name, r['model'], r['id'])].add(key)
            run_queries[key] = r.get('queryId')
            ids[r['id']] += 1
            stats['missing_query_refs'] += int(query_ids[str(r.get('queryId'))] != 1)
            stats['bad_details'] += int(not _detail_matches(root, r))
        stats['legacy_duplicates'] += sum(n-1 for n in ids.values())
        stats['duplicate_groups'] += sum(n>1 for n in ids.values())
        stats['platform_duplicates'] += sum(n-1 for n in keys.values())
        for table in ('sources', 'recs'):
            for r in _rows(root / (table+'.jsonl'), stats):
                stats[table] += 1
                try:
                    k = match_link(project.name, r, aliases)
                except AmbiguousObservation:
                    stats['unresolved_links'] += 1
                    continue
                except ValueError:
                    stats['invalid_keys'] += 1
                    continue
                if keys[k] != 1:
                    stats['unresolved_links'] += 1
                    continue
                stats['alias_matches'] += int(k[1] != r['platform'])
                if r.get('queryId') != run_queries[k]:
                    stats['wrong_query_links'] += 1
                if table == 'sources':
                    if not isinstance(r.get('id'), str) or not r['id']:
                        stats['invalid_keys'] += 1
                        continue
                    sources[k, r['id']] += 1
                else:
                    support = r.get('supportedBy') or []
                    if not isinstance(support, list):
                        stats['malformed_rows'] += 1
                        continue
                    stats['support_refs'] += len(support)
                    stats['unresolved_support'] += sum(sources[k, str(s)] != 1 for s in support)
        stats['source_id_conflicts'] += sum(n-1 for n in sources.values())
    return dict(stats)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project_root', type=Path)
    print(json.dumps(inspect_projects(parser.parse_args().project_root), sort_keys=True))
