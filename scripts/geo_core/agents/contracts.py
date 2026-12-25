"""Immutable definitions. Agents, observation providers and programs are distinct."""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from types import MappingProxyType


@dataclass(frozen=True)
class AgentSpec:
    id: str
    name: str
    responsibility: str
    prompt: str
    context: str
    output: str
    evaluation: str
    model: str = '任务指定模型'
    skills: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    memory: str = '仅使用本次授权范围内的输入'
    version: int = 1

    @property
    def revision(self):
        # Definition identity only. Actual prompt and skill hashes belong to the attempt.
        data = json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)
        return sha256(data.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Binding:
    kind: str
    executor: str
    role: str = ''
    category: str = 'agent'


def compile_catalog(specs, bindings):
    roles, jobs = {}, {}
    for spec in specs:
        if spec.id in roles or spec.version < 1 or not all((
            spec.id, spec.name, spec.responsibility, spec.prompt, spec.context,
            spec.output, spec.evaluation, spec.model, spec.memory,
        )):
            raise ValueError('重复或不完整的 Agent 定义 ' + spec.id)
        roles[spec.id] = spec
    for item in bindings:
        if not item.kind or not item.executor or item.kind in jobs:
            raise ValueError('重复或不完整的任务绑定 ' + item.kind)
        if item.category == 'agent':
            if item.role not in roles:
                raise ValueError('未知 Agent ' + item.role)
        elif item.category not in ('observation', 'tool') or item.role:
            raise ValueError('非法任务类别 ' + item.kind)
        jobs[item.kind] = item
    return MappingProxyType(roles), MappingProxyType(jobs)


def reference(spec):
    return dict(id=spec.id, name=spec.name, version=spec.version, revision=spec.revision)
