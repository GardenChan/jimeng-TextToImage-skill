# 即梦文生图 Skill (Jimeng Text-to-Image)

一个用于 [CodeBuddy](https://www.codebuddy.ai/) 的 Skill 扩展包，提供基于火山引擎**即梦文生图 3.1 API** 的 AI 图片生成能力。

## ✨ 功能特性

- 🎨 **文字生成图片** — 通过自然语言描述生成高质量图片
- 📝 **提示词指南** — 内置完整的提示词编写最佳实践
- 🔄 **一键生图** — 自动完成提交任务 → 轮询状态 → 保存图片的完整流程
- 📐 **多种尺寸** — 支持标清 1K 和高清 2K，涵盖 1:1、4:3、16:9 等多种比例
- 🖊️ **水印配置** — 可选添加中/英文 AI 生成水印
- ⚡ **火山引擎 V4 签名** — 内置完整鉴权实现，开箱即用

## 📁 Skill 结构

```
jimeng-text-to-image/
├── SKILL.md                          # Skill 核心指令文件
├── scripts/
│   └── jimeng_t2i.py                # 文生图 Python 脚本 (submit / query / generate)
└── references/
    ├── api_reference.md             # 即梦 3.1 API 完整接口文档
    └── prompt_guide.md              # 提示词编写指南
```

## 🚀 前置条件

### 1. 火山引擎 API 凭证

需要设置环境变量：

```bash
export VOLC_ACCESSKEY='your-access-key-id'
export VOLC_SECRETKEY='your-secret-access-key'
```

获取方式：[火山引擎控制台](https://console.volcengine.com/) → 访问控制 → API 访问密钥

### 2. Python 依赖

```bash
pip install requests
```

## 📖 使用方式

### 作为 CodeBuddy Skill 使用

将 `jimeng-text-to-image/` 目录放到 CodeBuddy 的 skills 目录中，然后在对话中提及生图相关需求即可自动触发。

触发关键词：`生成图片`、`画一张`、`文生图`、`generate an image`、`draw`、`create a picture` 等。

### 独立使用脚本

```bash
# 一键生图（推荐）
python3 jimeng-text-to-image/scripts/jimeng_t2i.py generate \
  --prompt "一只橘猫坐在窗台上，阳光洒落，水彩画风格" \
  --width 1328 --height 1328 \
  --output-dir ./generated-images

# 仅提交任务
python3 jimeng-text-to-image/scripts/jimeng_t2i.py submit \
  --prompt "赛博朋克城市夜景"

# 查询任务结果
python3 jimeng-text-to-image/scripts/jimeng_t2i.py query \
  --task-id "7392616336519610409" \
  --output-dir ./generated-images
```

## 📐 支持的图片尺寸

| 分辨率 | 比例 | 宽 × 高 |
|--------|------|----------|
| 标清 1K | 1:1 | 1328 × 1328 |
| 标清 1K | 4:3 | 1472 × 1104 |
| 标清 1K | 3:2 | 1584 × 1056 |
| 标清 1K | 16:9 | 1664 × 936 |
| 标清 1K | 21:9 | 2016 × 864 |
| 高清 2K | 1:1 | 2048 × 2048 |
| 高清 2K | 4:3 | 2304 × 1728 |
| 高清 2K | 3:2 | 2496 × 1664 |
| 高清 2K | 16:9 | 2560 × 1440 |
| 高清 2K | 21:9 | 3024 × 1296 |

## 📄 License

MIT
