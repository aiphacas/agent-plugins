"""从单一真相源一键生成全平台展开插件目录(plugins/*)与标准压缩包(dist/*.zip)。

用法:
    python scripts/build.py
    python scripts/build.py --check   # CI 模式: 校验 Schema/脱敏并确认仓库产物无未提交漂移
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
PLUGINS_DIR = ROOT / "plugins"
DIST_DIR = ROOT / "dist"

FIXED_ZIP_TIME = (2026, 12, 14, 0, 0, 0)
PRIVATE_IP_RE = re.compile(r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")
SECRET_TOKEN_RE = re.compile(r"\b(?:gho_|ghp_|aip_)[A-Za-z0-9_\-]{12,}\b")

AGENT_PLUGINS_ALLOWED_KEYS = {
    "$schema", "name", "version", "description", "author",
    "homepage", "repository", "license", "keywords", "extensions",
}
AGENT_PLUGINS_AUTHOR_KEYS = {"name", "email", "url"}
AGENT_PLUGINS_NAME_RE = re.compile(r"^(?!.*(?:--|\.\.))[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")


def _dump_json(obj: dict) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _read_lf(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _load_assets() -> Tuple[dict, str, str, str, bytes, bytes]:
    meta = json.loads(_read_lf(ROOT / "source" / "meta.json"))
    skill_md = _read_lf(ROOT / "skills" / "aiphacas-chem-rd" / "SKILL.md")
    agent_md = _read_lf(ROOT / "agents" / "aiphacas-chemistry-rd-expert.md")
    rules_md = _read_lf(ROOT / "rules" / "AGENTS.md")
    logo_svg = _read_lf(ROOT / "assets" / "logo.svg").encode("utf-8")
    logo_png = (ROOT / "assets" / "logo.png").read_bytes()
    return meta, skill_md, agent_md, rules_md, logo_svg, logo_png


def _platform_readme(meta: dict, title: str, install_steps: List[str], agent_key: str = "") -> bytes:
    base_token_url = str(meta.get("tokenUrl") or "https://agent.aiphacas.com/mcp-token").rstrip("/")
    token_direct_url = f"{base_token_url}?agent={agent_key}" if agent_key else base_token_url
    lines = [
        f"# {meta['displayName']['zh']}（{title}）",
        "",
        meta["description"]["zh"],
        "",
        f"- 远程 MCP 服务地址：`{meta['mcpUrl']}`",
        f"- 直达 Token 生成页：{token_direct_url}",
        f"- 接入与 Token 文档：{meta['docUrl']}",
        f"- 官方仓库：{meta['repository']}",
        f"- 平台首页：{meta['homepage']}",
        f"- 版本：`{meta['version']}`",
        "",
        "## 安装与接入步骤",
        "",
    ]
    for idx, step in enumerate(install_steps, 1):
        lines.append(f"{idx}) {step}")
    lines += [
        "",
        "## 包含能力（7 个只读与受控计算 MCP 工具）",
        "",
        "1) `resolve_compound`：CAS / SMILES / InChIKey / 中英文名身份确认",
        "2) `get_compound_overview`：化合物基础信息、结构与报价一站式概览",
        "3) `check_catalog`：市场现货可得性与精选参考报价",
        "4) `search_reactions`：反应条件记录检索",
        "5) `submit_reaction_search`：发起反应搜索或反应式模板检索",
        "6) `submit_retrosynthesis`：发起逆合成路线分析",
        "7) `fetch_retrosynthesis`：读取逆合成候选路线、合成树与 AI 四项评分",
        "",
        "## 安全与合规声明",
        "",
        "- 当前插件仅开放只读查询与受控计算能力，不含下单、退款、改库存或写实验记录等任何业务写操作。",
        "- 受管制化学品（剧毒/易制毒/易制爆）由服务端强制拦截，依法不提供合成路线。",
        "- 逆合成路线与评分由算法生成，仅用于辅助评估，不替代实验验证与专业判断。",
        "",
    ]
    return "\n".join(lines).encode("utf-8")


def _build_workbuddy(meta: dict, skill_md: str, agent_md: str, logo_png: bytes) -> Dict[str, bytes]:
    plugin_json = {
        "name": meta["workbuddyName"],
        "version": meta["version"],
        "description": meta["description"]["en"],
        "author": {"name": meta["author"]["name"], "email": meta["author"]["email"]},
        "homepage": meta["homepage"],
        "license": meta["license"],
        "keywords": meta["keywords"],
        "agents": ["./agents/aiphacas-chemistry-rd-expert.md"],
        "skills": ["./skills/aiphacas-chem-rd"],
        "expertType": "agent",
        "agentName": meta["workbuddyName"],
        "displayName": meta["workbuddyDisplayName"],
        "profession": meta["profession"],
        "displayDescription": meta["description"],
        "avatar": "avatars/expert.png",
        "categoryId": meta["categoryId"],
        "defaultInitPrompt": meta["defaultInitPrompt"],
        "plugin": meta["workbuddyName"],
        "tags": meta["tags"],
        "quickPrompts": meta["quickPrompts"],
        "dependencies": {"mcpServers": "./.mcp.json"},
    }
    mcp_json = {
        "mcpServers": {
            "aiphacas": {
                "type": "http",
                "url": meta["mcpUrl"],
                "headers": {"Authorization": "Bearer ${AIPHACAS_API_TOKEN}"},
                "x-workbuddy": {
                    "displayName": {
                        "zh": "AIPHACAS 化学研发平台",
                        "en": "AIPHACAS Chemistry R&D Platform",
                    },
                    "description": {
                        "zh": "连接后可查询化合物身份与结构、市场可得性与报价、反应条件记录，并发起逆合成路线分析。仅按需调用，全部为只读或计算类操作。",
                        "en": "Look up compound identity and structure, commercial availability and pricing, reaction conditions, and run retrosynthesis analyses. Read-only and controlled compute only.",
                    },
                    "icon": "./avatars/aiphacas.png",
                    "auth": {
                        "type": "token",
                        "tokenSchema": {
                            "title": {"zh": "连接 AIPHACAS 账号", "en": "Connect your AIPHACAS account"},
                            "description": {
                                "zh": "新版 WorkBuddy 支持 OAuth 浏览器一键登录；若客户端弹出本表单，请粘贴在 agent.aiphacas.com 生成的 API Token。",
                                "en": "Enter your AIPHACAS API token generated from agent.aiphacas.com.",
                            },
                            "docUrl": f"{str(meta.get('tokenUrl') or 'https://agent.aiphacas.com/mcp-token').rstrip('/')}?agent=workbuddy",
                            "docLabel": {"zh": "直达生成 API Token", "en": "Generate API Token"},
                            "fields": [
                                {
                                    "key": "AIPHACAS_API_TOKEN",
                                    "label": {"zh": "AIPHACAS API Token", "en": "AIPHACAS API Token"},
                                    "placeholder": {"zh": "请输入 API Token", "en": "Enter API token"},
                                    "type": "password",
                                    "required": True,
                                    "description": {
                                        "zh": "将以 Authorization: Bearer 方式发送；平台按该账号权限返回数据。",
                                        "en": "Sent as Authorization: Bearer header; scoped to your account.",
                                    },
                                }
                            ],
                        },
                    },
                },
            }
        }
    }
    return {
        ".codebuddy-plugin/plugin.json": _dump_json(plugin_json),
        ".mcp.json": _dump_json(mcp_json),
        "agents/aiphacas-chemistry-rd-expert.md": agent_md.encode("utf-8"),
        "skills/aiphacas-chem-rd/SKILL.md": skill_md.encode("utf-8"),
        "avatars/expert.png": logo_png,
        "avatars/aiphacas.png": logo_png,
        "README.md": _platform_readme(
            meta,
            "WorkBuddy 专家插件包",
            [
                "在 WorkBuddy 客户端导入 `aiphacas-chem-workbuddy.zip`（或通过专家市场安装）。",
                "首次连接 `https://mcp.aiphacas.com/mcp` 时，新版客户端会自动打开浏览器完成 OAuth 授权。",
                "若使用手动 Token 模式，请直达 `https://agent.aiphacas.com/mcp-token?agent=workbuddy` 生成并粘贴。",
            ],
            agent_key="workbuddy",
        ),
    }


def _build_claude(meta: dict, skill_md: str, agent_md: str, logo_svg: bytes) -> Dict[str, bytes]:
    plugin_json = {
        "name": meta["name"],
        "version": meta["version"],
        "description": meta["description"]["zh"],
        "author": {"name": meta["author"]["name"], "email": meta["author"]["email"]},
        "homepage": meta["homepage"],
        "repository": meta["repository"],
        "license": meta["license"],
        "keywords": meta["keywords"],
    }
    mcp_json = {
        "mcpServers": {
            "aiphacas-chem-rd": {
                "type": "http",
                "url": meta["mcpUrl"],
            }
        }
    }
    return {
        ".claude-plugin/plugin.json": _dump_json(plugin_json),
        ".mcp.json": _dump_json(mcp_json),
        "agents/aiphacas-chemistry-rd-expert.md": agent_md.encode("utf-8"),
        "skills/aiphacas-chem-rd/SKILL.md": skill_md.encode("utf-8"),
        "assets/logo.svg": logo_svg,
        "README.md": _platform_readme(
            meta,
            "Claude Code / Cowork / 千问办公专家套件",
            [
                "Claude Code：运行 `/plugin marketplace add aiphacas/agent-plugins` 后执行 `/plugin install aiphacas-chem-rd@aiphacas`。",
                "Claude Cowork：在 Customize -> Plugins 中上传 `aiphacas-chem-claude.zip`。",
                "Claude Desktop / claude.ai：亦可在 Settings -> Connectors 添加远程 MCP `https://mcp.aiphacas.com/mcp` 并走 OAuth 登录。",
                "千问办公（企业空间）：本包遵循标准 `.claude-plugin/plugin.json` 结构，可直接作为专家套件上传；手动获取 Token 可直达 `https://agent.aiphacas.com/mcp-token?agent=claude`。",
            ],
            agent_key="claude",
        ),
    }


def _build_codex(meta: dict, skill_md: str, logo_svg: bytes) -> Dict[str, bytes]:
    portable_manifest = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": meta["name"],
        "version": meta["version"],
        "description": meta["description"]["en"],
        "author": {
            "name": meta["author"]["name"],
            "email": meta["author"]["email"],
            "url": meta["author"]["url"],
        },
        "homepage": meta["homepage"],
        "repository": meta["repository"],
        "license": meta["license"],
        "keywords": meta["keywords"],
    }
    portable_mcp_json = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
        "mcpServers": {
            "aiphacas-chem-rd": {
                "type": "streamable-http",
                "url": meta["mcpUrl"],
            }
        },
    }
    return {
        "plugin.json": _dump_json(portable_manifest),
        "mcp.json": _dump_json(portable_mcp_json),
        "skills/aiphacas-chem-rd/SKILL.md": skill_md.encode("utf-8"),
        "assets/logo.svg": logo_svg,
        "README.md": _platform_readme(
            meta,
            "OpenAI Codex / Agent Plugins 1.0.0 标准插件包",
            [
                "Codex 界面上传：在「创建插件」弹窗直接上传 `aiphacas-chem-codex.zip`（严格符合 Agent Plugins 1.0.0 Schema）。",
                "Codex CLI 命令行接入：`codex mcp add aiphacas-chem-rd --url https://mcp.aiphacas.com/mcp` 后执行 `codex mcp login aiphacas-chem-rd`。",
                "开启新会话后直接输入 CAS 号、化合物名称或 SMILES 即可调用易合成研发工具；如需手动 API Token 请直达 `https://agent.aiphacas.com/mcp-token?agent=codex`。",
            ],
            agent_key="codex",
        ),
    }


def _build_antigravity(meta: dict, skill_md: str, agent_md: str, rules_md: str, logo_svg: bytes) -> Dict[str, bytes]:
    plugin_json = {
        "name": meta["name"],
        "displayName": meta["displayName"]["zh"],
        "version": meta["version"],
        "description": meta["description"]["zh"],
        "author": {
            "name": meta["author"]["name"],
            "url": meta["author"]["url"],
        },
        "homepage": meta["homepage"],
        "repository": meta["repository"],
        "logo": "assets/logo.svg",
        "suggestedPrompts": meta["suggestedPrompts"][:3],
    }
    mcp_config = {
        "mcpServers": {
            "aiphacas-chem-rd": {
                "url": meta["mcpUrl"],
            }
        }
    }
    return {
        "plugin.json": _dump_json(plugin_json),
        "mcp_config.json": _dump_json(mcp_config),
        "rules/AGENTS.md": rules_md.encode("utf-8"),
        "agents/aiphacas-chemistry-rd-expert.md": agent_md.encode("utf-8"),
        "skills/aiphacas-chem-rd/SKILL.md": skill_md.encode("utf-8"),
        "assets/logo.svg": logo_svg,
        "README.md": _platform_readme(
            meta,
            "Antigravity 原生插件包",
            [
                "将 `aiphacas-chem-antigravity.zip` 解压为 `aiphacas-chem-rd/`，放到 `~/.gemini/config/plugins/`（全局）或 `.agents/plugins/`（工作区）。",
                "Antigravity 会自动发现 `plugin.json`、`mcp_config.json`、`skills/`、`agents/` 与 `rules/AGENTS.md`。",
                "首次连接 `https://mcp.aiphacas.com/mcp` 按提示完成易合成账号 OAuth 登录即可使用；如需手动 Token 可直达 `https://agent.aiphacas.com/mcp-token?agent=antigravity`。",
            ],
            agent_key="antigravity",
        ),
    }


def _build_doubao(meta: dict, skill_md: str, logo_png: bytes) -> Dict[str, bytes]:
    # 严格遵守 @doubao-dev/cli 官方标准协议插件结构:
    # - 根 plugin.json(Agent Plugins 1.0.0 + extensions["com.doubao"] 必填展示项与图标)
    # - 根 mcp.json(type: streamable-http, 不含 ${ENV} 占位头; 服务端已支持标准 MCP OAuth + DCR)
    # - skills/<name>/SKILL.md(含 name/description/metadata.display_name/display_description)
    # - com.doubao/assets/icon.png(512x512 PNG <= 500KB)
    plugin_json = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": meta["name"],
        "version": meta["version"],
        "description": meta["description"]["zh"],
        "author": {
            "name": meta["author"]["name"],
            "email": meta["author"]["email"],
            "url": meta["author"]["url"],
        },
        "homepage": meta["homepage"],
        "repository": meta["repository"],
        "license": meta["license"],
        "keywords": meta["keywords"],
        "extensions": {
            "com.doubao": {
                "displayName": {
                    "zh": "易合成化学研发助手",
                    "en": "AIPHACAS Chemistry R&D",
                },
                "displayDescription": {
                    "zh": meta["description"]["zh"],
                    "en": meta["description"]["en"],
                },
                "icon": "./com.doubao/assets/icon.png",
                "chatIcon": "./com.doubao/assets/icon.png",
                "mcpServers": {
                    "aiphacas-chem-rd": {
                        "displayName": {
                            "zh": "易合成 AIPHACAS 化学研发平台",
                            "en": "AIPHACAS Chemistry R&D Platform",
                        },
                        "displayDescription": {
                            "zh": "提供化合物身份确认、一站式概览、现货参考报价、文献反应条件检索与逆合成路线规划（只读与受控计算）。",
                            "en": "Compound identification, overview, catalog pricing, reaction lookup, and retrosynthesis route analysis.",
                        },
                        "icon": "./com.doubao/assets/icon.png",
                    }
                },
            }
        },
    }
    mcp_json = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
        "mcpServers": {
            "aiphacas-chem-rd": {
                "type": "streamable-http",
                "url": meta["mcpUrl"],
            }
        },
    }
    return {
        "plugin.json": _dump_json(plugin_json),
        "mcp.json": _dump_json(mcp_json),
        "skills/aiphacas-chem-rd/SKILL.md": skill_md.encode("utf-8"),
        "com.doubao/assets/icon.png": logo_png,
    }


def _build_skill_only(meta: dict, skill_md: str) -> Dict[str, bytes]:
    mcp_json = {
        "mcpServers": {
            "aiphacas-chem-rd": {
                "type": "http",
                "url": meta["mcpUrl"],
                "headers": {"Authorization": "Bearer ${AIPHACAS_API_TOKEN}"},
            }
        }
    }
    return {
        "SKILL.md": skill_md.encode("utf-8"),
        "mcp.json": _dump_json(mcp_json),
        "README.md": _platform_readme(
            meta,
            "通用纯技能包（豆包工作 / 千问工作 / 任意 Agent）",
            [
                "在豆包工作（我的技能 -> 上传技能）或千问办公（扩展 -> 技能 -> 上传技能）直接上传 `aiphacas-chem-skill.zip`。",
                "在对应平台的「连接器 / MCP 配置」中填入远程 Streamable HTTP 地址 `https://mcp.aiphacas.com/mcp`。",
                "如平台需要手动 Token，请直达 `https://agent.aiphacas.com/mcp-token?agent=qwen`（或 `?agent=doubao`）生成后一键复制即用配置。",
            ],
            agent_key="qwen",
        ),
    }


def _validate_agent_plugins_1_0(pkg_name: str, files: Dict[str, bytes]) -> None:
    pj_raw = files.get("plugin.json")
    if not pj_raw:
        return
    pj = json.loads(pj_raw.decode("utf-8"))
    if pj.get("$schema") != "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json":
        return
    extra = set(pj.keys()) - AGENT_PLUGINS_ALLOWED_KEYS
    if extra:
        raise ValueError(f"[{pkg_name}] plugin.json 包含 Agent Plugins 1.0.0 禁止的顶层字段: {sorted(extra)}")
    name = pj.get("name")
    if not isinstance(name, str) or not (1 <= len(name) <= 64) or not AGENT_PLUGINS_NAME_RE.match(name):
        raise ValueError(f"[{pkg_name}] plugin.json name 非法: {name!r}")
    if "author" in pj:
        author = pj["author"]
        if not isinstance(author, dict):
            raise ValueError(f"[{pkg_name}] author 必须为对象(PortableAuthorModel)")
        bad_ak = set(author.keys()) - AGENT_PLUGINS_AUTHOR_KEYS
        if bad_ak:
            raise ValueError(f"[{pkg_name}] author 包含非法字段: {sorted(bad_ak)}")
    mcp_raw = files.get("mcp.json")
    if mcp_raw:
        mj = json.loads(mcp_raw.decode("utf-8"))
        if mj.get("$schema") != "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json":
            raise ValueError(f"[{pkg_name}] mcp.json 缺少标准 $schema")
        for srv_name, srv in (mj.get("mcpServers") or {}).items():
            if srv.get("type") not in ("stdio", "streamable-http", "sse"):
                raise ValueError(f"[{pkg_name}] mcp.json {srv_name} type 非法: {srv.get('type')!r}")


def _validate_files(pkg_name: str, files: Dict[str, bytes], required: List[str]) -> None:
    for req in required:
        if req not in files:
            raise ValueError(f"[{pkg_name}] 缺少必需文件: {req}")
    for rel_path, content in files.items():
        if rel_path.endswith(".json"):
            json.loads(content.decode("utf-8"))
        if rel_path.endswith((".md", ".json", ".yaml", ".yml")):
            text = content.decode("utf-8")
            if PRIVATE_IP_RE.search(text):
                raise ValueError(f"[{pkg_name}] 文件 {rel_path} 包含内网 IP 地址")
            if SECRET_TOKEN_RE.search(text):
                raise ValueError(f"[{pkg_name}] 文件 {rel_path} 包含疑似明文凭据")
    _validate_agent_plugins_1_0(pkg_name, files)


def _write_dir(dest_dir: Path, files: Dict[str, bytes]) -> None:
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    for rel_path, content in sorted(files.items()):
        target = dest_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


def _write_zip(dest_zip: Path, files: Dict[str, bytes]) -> Tuple[int, str]:
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel_path in sorted(files.keys()):
            zi = zipfile.ZipInfo(filename=rel_path, date_time=FIXED_ZIP_TIME)
            zi.create_system = 3
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o100644 << 16
            zf.writestr(zi, files[rel_path])
    raw = dest_zip.read_bytes()
    return len(raw), hashlib.sha256(raw).hexdigest()


def build_all(check_only: bool = False) -> dict:
    meta, skill_md, agent_md, rules_md, logo_svg, logo_png = _load_assets()
    # 校验 marketplace.json 合法性
    mp_path = ROOT / ".claude-plugin" / "marketplace.json"
    if mp_path.is_file():
        json.loads(mp_path.read_text(encoding="utf-8"))

    specs = [
        (
            "workbuddy",
            "aiphacas-chem-workbuddy.zip",
            _build_workbuddy(meta, skill_md, agent_md, logo_png),
            [".codebuddy-plugin/plugin.json", ".mcp.json", "agents/aiphacas-chemistry-rd-expert.md", "skills/aiphacas-chem-rd/SKILL.md"],
        ),
        (
            "claude",
            "aiphacas-chem-claude.zip",
            _build_claude(meta, skill_md, agent_md, logo_svg),
            [".claude-plugin/plugin.json", ".mcp.json", "agents/aiphacas-chemistry-rd-expert.md", "skills/aiphacas-chem-rd/SKILL.md"],
        ),
        (
            "codex",
            "aiphacas-chem-codex.zip",
            _build_codex(meta, skill_md, logo_svg),
            ["plugin.json", "mcp.json", "skills/aiphacas-chem-rd/SKILL.md"],
        ),
        (
            "antigravity",
            "aiphacas-chem-antigravity.zip",
            _build_antigravity(meta, skill_md, agent_md, rules_md, logo_svg),
            ["plugin.json", "mcp_config.json", "rules/AGENTS.md", "skills/aiphacas-chem-rd/SKILL.md"],
        ),
        (
            "doubao",
            "aiphacas-chem-doubao.zip",
            _build_doubao(meta, skill_md, logo_png),
            ["plugin.json", "mcp.json", "skills/aiphacas-chem-rd/SKILL.md", "com.doubao/assets/icon.png"],
        ),
        (
            "skill-only",
            "aiphacas-chem-skill.zip",
            _build_skill_only(meta, skill_md),
            ["SKILL.md", "mcp.json"],
        ),
    ]

    packages = []
    for folder, filename, files, required in specs:
        _validate_files(filename, files, required)
        if not check_only:
            _write_dir(PLUGINS_DIR / folder, files)
            size, sha256 = _write_zip(DIST_DIR / filename, files)
        else:
            existing = DIST_DIR / filename
            if not existing.is_file():
                raise ValueError(f"缺少构建产物: dist/{filename}，请先运行 python scripts/build.py")
            raw = existing.read_bytes()
            size, sha256 = len(raw), hashlib.sha256(raw).hexdigest()
        packages.append({
            "target": folder,
            "filename": filename,
            "size": size,
            "sha256": sha256,
            "files": sorted(files.keys()),
        })

    manifest = {
        "name": meta["name"],
        "version": meta["version"],
        "mcp_url": meta["mcpUrl"],
        "doc_url": meta["docUrl"],
        "repository": meta["repository"],
        "packages": packages,
    }
    if not check_only:
        (DIST_DIR / "manifest.json").write_bytes(_dump_json(manifest))
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Build & validate AIPHACAS cross-platform agent plugins.")
    parser.add_argument("--check", action="store_true", help="Validate schemas and artifacts without rewriting files.")
    args = parser.parse_args()
    manifest = build_all(check_only=args.check)
    verb = "Verified" if args.check else "Built"
    print(f"{verb} {len(manifest['packages'])} plugin packages (v{manifest['version']}):")
    for pkg in manifest["packages"]:
        print(f"  - {pkg['filename']:32s} {pkg['size']:7d} B  sha256={pkg['sha256'][:12]}  files={len(pkg['files'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
