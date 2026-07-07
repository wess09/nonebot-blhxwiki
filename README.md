# nonebot-plugin-blhxwiki

`blhx-wiki-mirai-plugin` 的 NoneBot2 / OneBot v11 迁移版本。仓库内保留了原 Mirai 插件源码快照：`legacy/blhx-wiki-mirai-plugin/`。

## 功能状态

已迁移：

- `wiki` / `.wiki` / `/wiki` / `yls` 查询入口
- 舰船、装备、特殊兵装、榜单、建造时间、关卡页解析
- 舰船皮肤、本地原图、本地婚纱图查询
- 别名表与 `添加别名 [别名] [正式名]`
- 自动回复 `/reply`，支持文本与图片
- 群配置 `/wikiconfig clear|update|updateShipIcon|舰船装备详情|大建|猜老婆|涩涩`
- 模拟大建、活动池读取、猜老婆
- 群聊戳一戳触发配置语音查询
- 舰队科技筛选表 `wiki 筛选 [舰种] [科技属性] [页码]`
- wiki 名称列表更新持久化、装备缺失图标自动缓存
- 配置文件热重载、HTTP 缓存、图片读取、OneBot v11 消息发送

说明：原 Mirai 版本的 AWT 海报绘制已迁移为 `nonebot-plugin-htmlrender` 信息卡，并按现有资源包复刻碧蓝航线风格；渲染资源优先读取本地 `blhx-wiki` 数据目录。

## 运行要求

- Python 3.10+
- NoneBot2 2.5+
- OneBot v11 适配器

安装依赖：

```bash
pip install -e .
```

加载插件：

```python
nonebot.load_plugin("nonebot_plugin_blhxwiki")
```

## 数据目录

插件运行数据默认位于当前工作目录下的 `data/org.iris.wiki/`，与原 Mirai 插件资源布局保持一致。也可以通过 NoneBot 配置项 `blhxwiki_data_dir` 或环境变量 `BLHXWIKI_DATA_DIR` 指定目录。

常用资源路径：

- `config/CommandConfig.yml`
- `config/AliasConfig.yml`
- `config/WikiConfig.yml`
- `config/AutoReplyConfig.yml`
- `config/RuntimeNameList.yml`
- `config/active_pool.json`
- `image/ship/`
- `image/equip/`
- `image/skin/`
- `image/emoji/`

## 验证

离线测试矩阵见 `docs/offline-test-matrix.md`。

```bash
py -3.10 -m compileall src tests
uv run --python 3.10 --with pytest --with pytest-asyncio --with pyyaml --with beautifulsoup4 --with nonebot2 --with nonebot-adapter-onebot --with pillow --with httpx --with 'nonebot-plugin-htmlrender[filehost]' --with-editable . python -m pytest tests
```
