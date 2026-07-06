# nonebot-plugin-blhxwiki

`blhx-wiki-mirai-plugin` 的 NoneBot2 迁移版本，目标是保留原 Mirai 插件的碧蓝航线 Wiki 查询、模拟大建、猜老婆、自动回复和群配置能力。

当前仓库保留了原始 Mirai 插件源码快照，路径为 `legacy/blhx-wiki-mirai-plugin/`，用于迁移对照。

## 运行要求

- Python 3.10+
- NoneBot2 2.5+
- OneBot v11 适配器

## 加载插件

```python
nonebot.load_plugin("nonebot_plugin_blhxwiki")
```

## 数据目录

插件运行数据默认位于当前工作目录下的 `data/org.iris.wiki/`，与原 Mirai 插件资源布局保持一致。也可以通过 NoneBot 配置项 `blhxwiki_data_dir` 或环境变量 `BLHXWIKI_DATA_DIR` 指定目录。
