# libiqonlivers 开发者标准

## 1. 项目与许可证

libiqonlivers 是 IQ Online Studio 的通用版本查询库，采用 MIT License。

所有语言实现位于 res/。客户端不负责读取本机安装信息；调用者必须提供本地版本 JSON。

## 2. 支持语言

| 目录 | 语言与环境 | 依赖 |
|---|---|---|
| res/cpp | C++11；GNU、MinGW、Clang、MSVC、Termux GNU | libcurl、nlohmann/json |
| res/csharp | C#；WinForms、WPF | Newtonsoft.Json；System.Net.Http |
| res/python | 标准 Python 3 | 无第三方依赖 |
| res/javascript | 浏览器、Node.js 18+ | 无第三方依赖 |
| res/dart | Flutter Dart（移动端、桌面端、Web） | package:http |
| res/java | Java 8+；Android API 26+ 或启用 core library desugaring | Gson |
| res/kotlin | Kotlin、Android Studio | 调用 res/java 的 Java 核心 |
| res/go | Go 1.20+ | 无第三方依赖 |
| res/powershell | Windows PowerShell 5.1+ | 系统组件 |
| res/cmd | Windows CMD | 调用 PowerShell 5.1+ |
| res/shell | Linux、Termux POSIX Shell | curl、jq、awk、GNU date |

C99 不在支持范围内。

## 3. 数据源与文件路径

每个数据源都是静态文件根目录，不需要动态 API。客户端按配置顺序串行请求。

以 https://iqonlivers.onrender.com 为例：

| 路径 | 内容 |
|---|---|
| /vers.json | 全部 App 的合并 JSON |
| /ezcd.json | ezcd 的单 App JSON |
| /ezcd/app.txt | app 字段纯文本 |
| /ezcd/verCode.txt | verCode 字段纯文本 |

单 App 文件名中的标识必须与 JSON 内的 app 完全一致。字段 TXT 文件名与字段名一致。

存在于 JSON 中的字段生成对应 TXT。缺失字段不生成 TXT，访问返回 404；显式存在但值为空字符串的字段生成零字节 TXT。TXT 不添加 JSON 引号。字符串按原文输出，数字按十进制输出，数组或对象按 UTF-8 JSON 输出。

## 4. JSON 结构

单 App JSON：

~~~json
{
  "schemaVer": 1,
  "app": "ezcd",
  "name": "ezCD",
  "verFull": "1.9.2_33",
  "verName": "1.9.2",
  "verDate": "2026-12-03",
  "verCode": 33,
  "urlWeb": "",
  "urlUpdate": "",
  "urlDown": "",
  "note": ""
}
~~~

合并 JSON：

~~~json
{
  "schemaVer": 1,
  "apps": {
    "ezcd": {
      "app": "ezcd",
      "name": "ezCD",
      "verFull": "1.9.2_33",
      "verName": "1.9.2",
      "verDate": "2026-12-03",
      "verCode": 33
    }
  }
}
~~~

schemaVer 是数据库结构版本，当前为整数 1。单 App JSON 和合并 JSON 根节点都必须包含 schemaVer。合并 JSON 的 apps 是以 app 标识为键的对象；其中每条记录必须包含与键完全一致的 app。apps 内的记录不重复包含 schemaVer。

app 是唯一必填的业务字段。name、verFull、verName、verDate、verCode、urlWeb、urlUpdate、urlDown、note 均可省略。四个版本字段可以任意选择一个或多个。缺失字段应省略，不使用 null。未知字段必须保留，供原程序读取。

已知字段类型：app、name、verFull、verName、verDate、urlWeb、urlUpdate、urlDown、note 为字符串；verCode 为非负 JSON 整数。schemaVer 为整数。未知字段可以是任意合法 JSON 值。

JSON 使用 UTF-8。客户端验证 schemaVer 和 app；不提前检查所有可选字段，版本比较只验证当前实际使用的字段。

## 5. app 标识

允许字符集为 URL 路径段字符集与主流操作系统文件名字符集交集，再去除大写字母。ASCII 实现白名单：

~~~text
abcdefghijklmnopqrstuvwxyz
0123456789
- . _ ~ ! $ & ' ( ) + , ; = @
~~~

不允许斜杠、反斜杠、冒号、问号、井号、百分号、空格或大写字母。单独的 . 和 ..、尾随句点、Windows 保留设备名（CON、PRN、AUX、NUL、COM1–COM9、LPT1–LPT9、CONIN$、CONOUT$）无效。所有语言使用相同规则。

## 6. 客户端接口

每种语言提供等价功能；命名遵循语言习惯。

| 功能 | 说明 |
|---|---|
| getRawApp(app) | 获取单 App 原始 JSON 文本，不重新序列化 |
| getApp(app) | 获取并解析单 App JSON |
| getField(app, field) | 从单 App JSON 读取任意字段，保留 JSON 类型 |
| getFieldText(app, field) | 读取字段 TXT 原始文本 |
| getRawAll() | 获取合并 JSON 原始文本 |
| getAll() | 获取并解析合并 JSON |
| check(localJson) | 获取远端 App JSON 并比较版本 |

getRawApp/getApp/getField/getFieldText 使用 /{app}.json 或 /{app}/{field}.txt。getRawAll/getAll 使用 /vers.json。check 统一接受本地单 App JSON 字符串。C++ 另提供 nlohmann::json 重载；Python 和 JavaScript 也接受已解析对象。

getField 返回字符串、数字、布尔值、数组、对象或 null；字段不存在时按当前源失败处理并尝试下一个数据源。getFieldText 返回原始文本，空文本是有效结果。

## 7. 数据源与故障切换

默认顺序：

1. https://iqonli.com/vers
2. https://iqonlivers.onrender.com
3. https://raw.githubusercontent.com/iqonli/vers/main
4. https://cdn.jsdelivr.net/gh/iqonli/vers@main
5. https://iqonli.github.io/vers

调用者可以传入自定义源列表，列表顺序即请求顺序。所有请求串行执行，每个源默认超时 5 秒。请求使用 HTTPS、跟随 HTTP 重定向，并发送 Cache-Control: no-cache。

以下情况切换下一个源：网络/DNS/TLS 错误、超时、非 2xx HTTP 状态、空的必需 JSON、JSON 解析失败、schemaVer 不支持、app 与请求标识不一致、合并数据库结构无效、请求字段不存在。

一个源返回结构有效的数据后立即停止。版本比较得到 UPDATE、SAME、OLDER 或无法比较，不会再切换数据源。比较失败返回 ERROR。

浏览器 JavaScript 的 CORS 拦截视为当前源请求失败；Node.js 不受浏览器 CORS 限制。CORS 不影响 Standard 客户端。

## 8. 版本比较

比较方向：比较远端版本相对于本地版本。返回正数表示远端较新，零表示相同，负数表示远端较旧。

固定优先级：

1. verCode
2. verDate
3. verName
4. verFull

从高到低寻找第一个双方均能合法比较的同名字段。该字段一旦比较成功，无论结果为大于、小于或等于，都立即结束。字段缺失或当前字段无法比较时进入下一级。禁止跨字段拼凑。四级均无法比较时返回 ERROR。

### 8.1 verCode

双方都必须是非负 JSON 整数。负数、浮点数、字符串、布尔值、缺失值均跳过此级。Standard 实现使用本语言可精确处理的整数范围；超出能力时跳过此级，不报致命错误。JavaScript 仅比较 Number.isSafeInteger 范围内的值（0 至 9007199254740991）。

### 8.2 verDate

只接受：

- YYYY-MM-DD
- YYYY-MM-DDTHH:mm:ssZ
- YYYY-MM-DDTHH:mm:ss+HH:mm
- YYYY-MM-DDTHH:mm:ss-HH:mm

日期按 UTC 00:00:00 处理。带时区的时间转换为 UTC 后比较。日期必须真实存在，时分秒及偏移必须合法；不带时区的日期时间、分数秒和其他格式均视为不可比较，进入下一级。

### 8.3 verName 与 verFull

两者使用完全相同的算法。允许字符只有数字和 . + - _。

若任一字符串含有允许字符以外的字符，整串按 Unicode 码点顺序比较。

若双方均只含允许字符，分别提取各自首次出现的分隔符顺序（重复分隔符只记录一次）。取双方共同出现的分隔符，检查它们在两边的相对顺序；相对顺序不一致则此级不可比较，进入下一级。某一方缺少另一方使用的分隔符是允许的。

随后以四种分隔符切分数字段。空段视为 0，缺失的尾部字段补 0。数字字段按任意长度非负十进制整数比较：去除前导零后先比较长度，再逐位比较，不转换成固定宽度整数。

示例：

| A | B | 结果 |
|---|---|---|
| 1.9 | 1.9.0 | 相同 |
| 1.9 | 1.8.0 | A 较新 |
| 1..3 | 1.0.3 | 相同 |
| .1.9.3. | 0.1.9.3.0 | 相同 |
| 1.9.10 | 1.9.2 | A 较新 |
| 1.2+3-4_5 | 1.2-3+4_5 | 此级不可比较 |
| 1.3_105+6346 | 1.4_4964679494667679494958+1145141919810.1.1 | B 较新 |

Unicode 比较不进行大小写转换或规范化。

## 9. check 返回值

统一状态：

- UPDATE：远端较新。
- SAME：版本相同。
- OLDER：远端较旧。
- ERROR：获取失败或四级均无法比较。

结果包含 status、comparedBy、source、remote、error。comparedBy 是实际完成比较的字段；source 是成功数据源。错误时提供可读错误信息。

各语言使用适合本语言的对象/结构体/字典表示，但字段语义一致。

## 10. HTTP 与数据保留

- 默认每个源超时 5 秒；调用者可以覆盖。
- 仅接受 2xx。
- 允许 HTTP 重定向。
- 保留原始 JSON 文本；不得通过解析后重新序列化替代 getRawApp/getRawAll 的返回值。
- JSON 解析后保留未知字段和原始 JSON 类型。
- 不缓存版本结果；每次调用按源顺序请求。
- 不因版本相等、较旧或比较失败而切换源。

## 11. JavaScript 特别规则

浏览器与 Node.js 共用 res/javascript/vers.js。浏览器 CORS 错误按请求失败处理并尝试下一源；Node.js 不受 CORS 限制。

JavaScript 的 verCode 只比较安全整数。超出安全整数范围时跳过 verCode，继续 verDate、verName、verFull。verName/verFull 的数字段使用十进制字符串比较，不使用 Number。

## 12. 错误处理

单次请求所有数据源均失败时，报告所有源失败的汇总错误。字段不存在、JSON 格式无效、schemaVer 不支持、app 不匹配均按当前源失败处理并继续下一源。

一旦取得有效 App JSON，check 的比较阶段不再访问其他源。没有可比较字段时返回 ERROR，并保留已成功源及远端记录信息。

## 13. 依赖

C++：libcurl、nlohmann/json。  
C#：Newtonsoft.Json、System.Net.Http。  
Python：标准库。  
JavaScript：fetch、JSON。  
Dart：package:http。  
Java：Gson、HttpURLConnection。  
Kotlin：调用 Java 核心。  
Go：标准库。  
PowerShell：系统自带 HTTP 与 JSON 命令。  
CMD：调用 PowerShell。  
POSIX Shell：curl、jq。


## 14. 自动化验证

.github/workflows/ 为各语言分别配置 GitHub Actions，支持 push、pull_request 和手动 workflow_dispatch。C++、C#、Python、JavaScript、Dart、Java/Kotlin、Go、PowerShell、CMD 和 POSIX Shell 均有独立验证工作流。

tests/ 使用本地 HTTP fixture，不依赖正式数据站点。测试覆盖数据源故障切换、原始 JSON、字段 JSON、字段 TXT（含零字节文本）、合并数据库、App 标识校验、版本字段优先级、版本比较方向、分隔符顺序、时区换算和不可比较状态。CI 负责实际编译/运行，不以静态检查代替可执行测试。
