# Offline Test Matrix

这些测试不连接真实机器人、不依赖真实 QQ/OneBot 运行时，通过纯函数、NoneBot `~none` 驱动加载、HTML fixture、临时数据目录和 monkeypatch 验证插件功能。

## 覆盖范围

| 功能 | 测试位置 |
| --- | --- |
| 插件配置初始化、YAML 读写、热重载、内置/用户别名合并 | `tests/test_config.py` |
| wiki 搜索页、本地模糊搜索、搜索直达详情路由 | `tests/test_parser.py`, `tests/test_handlers.py` |
| 舰船属性、出处、皮肤、科技点、评价、语音解析 | `tests/test_parser.py` |
| 装备属性、装备出处、特殊兵装解析 | `tests/test_parser.py` |
| 榜单、建造时间、关卡掉落解析 | `tests/test_parser.py` |
| 本地皮肤原图、婚纱图、舰船原图路径解析 | `tests/test_parser.py` |
| HTTP 文本/二进制缓存、缓存清理 | `tests/test_messages.py` |
| wiki 名称列表更新持久化、装备名称更新、头像更新、科技点更新 | `tests/test_update.py` |
| OneBot 文本、图片、语音、自动回复消息构建，多图合并转发 fallback | `tests/test_messages.py`, `tests/test_handlers.py` |
| HTML 信息卡渲染、装备图标缓存、预览图、BufferImagesData、图片工具 | `tests/test_messages.py`, `scripts/render_previews.py` |
| wiki 命令文本解析、无空格智能解析、别名添加、戳一戳配置查询 | `tests/test_handlers.py` |
| `/wikiconfig` 清缓存、群功能开关、涩涩开关、数据更新命令 | `tests/test_handlers.py`, `tests/test_update.py` |
| `/reply` set/reset/delete/list 生命周期与图片段保存 | `tests/test_handlers.py` |
| 模拟大建、活动池读取、概率校验、群禁用 | `tests/test_handlers.py` |
| 猜老婆普通消息入口、题目生成和消息构建 | `tests/test_handlers.py` |
| 舰队科技筛选表与运行时数据刷新 | `tests/test_handlers.py`, `tests/test_update.py`, `tests/test_messages.py` |

## 验证命令

```bash
py -3.10 -m compileall src tests
uv run --python 3.10 --with pytest --with pytest-asyncio --with pyyaml --with beautifulsoup4 --with nonebot2 --with nonebot-adapter-onebot --with pillow --with httpx --with 'nonebot-plugin-htmlrender[filehost]' --with-editable . python -m pytest tests
```

## 边界

这些测试验证插件业务逻辑和消息构建，不验证真实 QQ 客户端展示效果、真实网络页面实时结构变化、真实 OneBot 实现对图片/语音上传的差异。

必要时可额外对真实 Biligame Wiki 页面做人工烟测，覆盖舰船、装备、特殊兵装、关卡、建造时间与榜单查询；这类检查依赖网络和实时页面结构，不纳入离线测试矩阵。
