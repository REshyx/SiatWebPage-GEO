"""仓库内的静态资源与依赖。项目数据位置由 config.project_root() 管理。"""
from pathlib import Path

CORE = Path(__file__).resolve().parent
SCRIPTS = CORE.parent
SKILLS = CORE / 'skills'
RUN = SCRIPTS / 'run'
UI = SCRIPTS.parent / 'ui'
