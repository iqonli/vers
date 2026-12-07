# libiqonlivers

MIT 许可的多语言版本查询库。获取原始 JSON、读取任意字段、读取纯文本字段，并按统一规则比较版本。

实现全部位于 [`lib/`](lib/)，支持 C++、C#、Python、JavaScript、Dart、Java、Kotlin、Go、PowerShell、CMD 和 POSIX Shell。

Python：将 `lib/python/vers.py` 放入项目。

```python
import json
from pathlib import Path
from vers import VersClient

sources = json.loads(Path("lib/sources.json").read_text(encoding="utf-8"))
client = VersClient(sources=sources)
record = client.get_app("demo")
raw = client.get_raw_app("demo")
result = client.check('{"schemaVer":1,"app":"demo","verCode":12}')
print(result["status"])
```

JavaScript（Node.js，在项目根目录运行）：

```javascript
const { VersClient } = require("./lib/javascript/vers.js");
const sources = require("./lib/sources.json");
const client = new VersClient({ sources });
async function main() {
  const result = await client.check('{"schemaVer":1,"app":"demo","verCode":12}');
  console.log(result.status);
}
main().catch(console.error);
```

源只维护在 [`lib/sources.json`](lib/sources.json)，按数组顺序尝试。各语言读取并解析该文件后，传入构造函数或源配置接口；库内默认列表为空。修改清单无需修改各语言实现，运行中的客户端重新读取后调用替换接口即可。文件路径由应用决定。

浏览器用 `fetch("lib/sources.json").then(r => r.json())` 读取，随后传给 `new Vers.VersClient({ sources })`。支持追加、完全替换源列表及自定义超时。库不读取本机安装信息，也不下载或安装更新。

真实版本数据位于 [`a/`](a/)，客户端不会自动访问。

协议、接口及依赖见 [`standard.md`](standard.md)。自动化验证见 [Actions](https://github.com/iqonli/vers/actions)。

一键发布：在 GitHub Actions Secrets 添加 `NEKOWEB_API_KEY`、`NEOCITIES_API_KEY`，进入 [Publish Nekoweb and Neocities](https://github.com/iqonli/vers/actions/workflows/publish-mirrors.yml)，点击 **Run workflow**。`a/` 更新到主分支也会自动发布。内容上传至两个站点的 `/vers/`，新增或覆盖同名文件；Nekoweb 使用站点目录 `/iqonli.nekoweb.org/vers`，Neocities 使用 `vers/`。两个任务独立运行，结果页提供访问链接。
