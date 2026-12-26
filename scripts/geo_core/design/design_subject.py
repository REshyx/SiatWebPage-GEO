"""Neutral commission supplied to design and review. No industry or motif lookup."""
from ..reports import business_case
from . import report_colors
from ..study import checked

COMMISSION="""先锁定 brand 指定的被研究品牌，provider 是该品牌的经营者。把这份报告及调研过程从现实交易中拿掉，再读 brief 和 products。报告编制者、读者与研究工具均不自动代表这笔交易中的任何一方。根据项目资料、目标和决策线索，判断这个品牌以什么身份为谁交付什么。把本项目提供的价值与客户自己的行业、拟议用途、设备、货物、合作方及调研手段区分开。决策线索与总编建议只是假设，不能覆盖明确资料。资料不足时写待核，保留已知事实，不能补造业务。
先写 commission，再设计三案。commission 是简短的业务定义，字段为 provider（本项目的经营角色）、buyer（接收者）、offering（可交付或选择的对象）、context（只属于客户或应用场景的干扰项，无则写无）、invariant（替换上述干扰项后仍成立的核心关系）。每字段不超过六十字。
做一次换位检验。换掉某个客户、用途或工具，本项目依然提供什么？如果改由客户本人经营，画面应该怎样不同？以主体仍负责的关系为原型。若客户的活动恰是品牌直接售卖的体验，就可以成为主角。不要把识别结果写成行业词清单。
"""
DIRECTION=COMMISSION+"""找出让这个项目区别于其他同类的真实结构与动作，让形态本身表现交付。服务可从人或对象之间的联系、空间组织、过程变化中选择有依据的隐喻。先想一幅行业读者能认出的画，再选择数学画法。去掉名字、说明和颜色后，作品仍应让人看出提供方在做什么。三案分别寻找不同的构图逻辑。切勿把可替换的应用场景或研究流程当成整幅主体。"""


def facts(s):
    def short(v,n):
        return report_colors.clean(v,n)
    decisions=[]
    for row in business_case.sectors(s)[:6]:
        if not isinstance(row,dict):continue
        item={key:short(row.get(key),92) for key in ('buyer','unit','criterion','record') if row.get(key)}
        if item and item not in decisions:decisions.append(item)
    return dict(products=short(s.get('products'),260),brief=short(s.get('brief'),700),
                goal=short(s.get('goal'),260),decisionHints=decisions)


def read(raw):
    checked(isinstance(raw,dict),'缺少设计业务定义')
    fields=('provider','buyer','offering','context','invariant')
    result={k:report_colors.clean(raw.get(k),100) for k in fields}
    checked(all(result.values()),'设计业务定义应说明角色、对象、交付、情境及核心关系')
    checked(result['offering']!=result['context'] or result['context']=='待核','请区分交付对象与应用情境')
    return result
