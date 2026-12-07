# libiqonlivers 开发者标准

MIT 许可证。各语言实现位于 `res/`，只负责查询和比较；本地版本由调用者提供。

## 数据格式

数据源是静态 HTTP(S) 根目录：

| 路径 | 内容 |
|---|---|
| `/demo.json` | 单 App JSON，文件名与 `app` 一致 |
| `/vers.json` | 合并 JSON |
| `/demo/verCode.txt` | 字段原文 |

```json
{"schemaVer":1,"app":"demo","name":"Demo App","verCode":12,"verName":"1.2.0","verDate":"2026-01-01","verFull":"1.2.0_12"}
```

```json
{"schemaVer":1,"apps":{"demo":{"app":"demo","verCode":12}}}
```

根节点必须有整数 `schemaVer: 1`。合并记录的 `app` 必须与键一致，记录内不重复写 `schemaVer`。`app` 是唯一必填业务字段。

| 字段 | 类型 |
|---|---|
| `app`, `name`, `verFull`, `verName`, `verDate`, `urlWeb`, `urlUpdate`, `urlDown`, `note` | 字符串 |
| `verCode` | 非负 JSON 整数 |
| 其他字段 | 任意 JSON 值，读取时保留 |

可选字段缺失时省略，不用 `null` 占位。客户端只验证结构版本、App 标识和当前使用的字段，不预检所有业务字段。

JSON 为 UTF-8。存在的字段生成同名 TXT；缺失字段返回 404。字符串输出原文（空字符串对应零字节文件），数字输出十进制，布尔值和 null 输出 JSON 字面量，数组和对象输出 JSON；不额外添加换行。

`app` 允许 ASCII 小写字母、数字及 `-._~!$&'()+,;=@`。不允许空值、单独的 `.` 或 `..`、尾随句点及 Windows 设备名 `con/prn/aux/nul/conin$/conout$/com1–com9/lpt1–lpt9`（含带扩展名形式）。

## 接口

命名遵循各语言习惯，功能一致：

| 接口 | 返回 |
|---|---|
| `getRawApp(app)` | 单 App 原始 JSON 文本，不重新序列化 |
| `getApp(app)` | 解析后的单 App 对象 |
| `getField(app, field)` | 任意 JSON 字段，保留类型；字段名区分大小写 |
| `getFieldText(app, field)` | 字段 TXT 原文，包括空文本 |
| `getRawAll()` / `getAll()` | 合并 JSON 原文 / 对象 |
| `check(localJson)` | 更新检查结果 |

`check` 接受本地单 App JSON 字符串；C++ 还接受 `nlohmann::json`，Python、JavaScript 还接受对象。TXT 字段名须非空且不含 `/` 或 `\`，请求时进行路径编码。JSON 字段读取允许空字符串键。

检查结果含 `status`、`comparedBy`、`source`、`remote`、`error`（各语言采用相应命名）。状态为 `UPDATE`（远端新）、`SAME`、`OLDER`、`ERROR`。无法比较时保留成功源和远端对象；获取失败时提供错误信息。其他读取接口通过异常或语言原生错误返回失败。

## 请求与切换源

默认源依次为：

1. `https://iqonli.com/vers`
2. `https://iqonlivers.onrender.com`
3. `https://raw.githubusercontent.com/iqonli/vers/main`
4. `https://cdn.jsdelivr.net/gh/iqonli/vers@main`
5. `https://iqonli.github.io/vers`

可自定义源与超时。按顺序串行请求，每源默认 5 秒，跟随重定向，只接受 2xx，发送 `Cache-Control: no-cache`，不缓存结果。浏览器部署须允许 CORS。

网络错误、超时、HTTP 失败、无效 JSON、结构版本不支持、App 不匹配、无效合并结构或请求字段缺失时切换下一源；全部失败则汇总错误。获得有效记录后立即停止，版本较旧、相等或无法比较均不触发切源。

## 比较规则

比较远端相对于本地，优先级固定为 `verCode → verDate → verName → verFull`。使用第一个双方都能合法比较的同名字段；相等也立即结束。缺失或不可比较才进入下一级，不跨字段拼接；全部不可比较返回 `ERROR`。

- **verCode**：双方均为非负整数。浮点值、字符串、布尔值跳过；超过实现精确整数范围时跳过。JavaScript、Dart 和 Shell 使用 `0–9007199254740991` 范围。
- **verDate**：接受 `YYYY-MM-DD` 或 `YYYY-MM-DDTHH:mm:ss` 加 `Z` / `±HH:mm`。日期必须真实存在，时分秒与偏移合法（偏移小时 00–23，分钟 00–59）。日期按 UTC 零时，时间换算 UTC 比较；无时区、分数秒及其他格式跳过。
- **verName / verFull**：算法相同。任一字符串含数字及 `.+-_` 以外的字符时，整串按 Unicode 码点比较，不转换大小写、不规范化。否则检查共同分隔符首次出现的相对顺序；顺序冲突则跳过此字段。按四种分隔符拆数字段，空段与缺失尾段补零；去前导零后先比长度、再逐位比数字，不受固定整数宽度限制。

| 本地 | 远端 | 结果 |
|---|---|---|
| `1.9` | `1.9.0` | SAME |
| `1..3` | `1.0.3` | SAME |
| `1.9.2` | `1.9.10` | UPDATE |
| `1.2+3-4` | `1.2-3+4` | 当前字段不可比较 |

## 环境与依赖

| 实现 | 环境 / 依赖 |
|---|---|
| C++ | C++11；libcurl、nlohmann/json |
| C# | .NET Framework 4.5+ / .NET；C# 7+ 编译器、Newtonsoft.Json、System.Net.Http、System.Numerics |
| Python | Python 3；标准库 |
| JavaScript | 浏览器 / Node.js 18+；fetch |
| Dart | Dart 3+ / Flutter；package:http；用完调用 `close()` |
| Java | Java 8+；Gson 2.11+；Android API 26+ 或 core library desugaring |
| Kotlin | 调用 Java 核心，依赖同上 |
| Go | Go 1.20+；标准库 |
| PowerShell / CMD | Windows PowerShell 5.1+；CMD 调用相邻 PowerShell 实现 |
| POSIX Shell | curl、jq、awk、GNU date；`. res/shell/vers.sh` 后调用 `vers_*` 函数 |

各语言 CI 运行本地 HTTP 集成测试及共用的 `tests/conformance.json` 比较用例；测试代码不进入库实现。
