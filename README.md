# libiqonlivers

MIT 许可的多语言版本查询库。获取原始 JSON、读取任意字段、读取纯文本字段，并按统一规则比较版本。

实现全部位于 [`lib/`](lib/)，支持 C++、C#、Python、JavaScript、Dart、Java、Kotlin、Go、PowerShell、CMD 和 POSIX Shell。

Python：将 `lib/python/vers.py` 放入项目。

```python
from vers import VersClient

client = VersClient(sources=["https://updates.example.com"])
client.add_sources(["https://mirror.example.com"])
# 完全替换：client.set_sources(["https://updates.example.com"])
record = client.get_app("demo")
raw = client.get_raw_app("demo")
result = client.check('{"schemaVer":1,"app":"demo","verCode":12}')
print(result["status"])
```

JavaScript：引入 `lib/javascript/vers.js`，浏览器使用 `Vers.VersClient`。

```javascript
const { VersClient } = require("./vers.js");
const client = new VersClient({ sources: ["https://updates.example.com"] });
async function main() {
  const result = await client.check('{"schemaVer":1,"app":"demo","verCode":12}');
  console.log(result.status);
}
main().catch(console.error);
```

默认源列表为空，使用前自行配置；支持追加、完全替换源列表及自定义超时。库不读取本机安装信息，也不下载或安装更新。

真实版本数据位于 [`a/`](a/)，客户端不会自动访问。

协议、接口及依赖见 [`standard.md`](standard.md)。自动化验证见 [Actions](https://github.com/iqonli/vers/actions)。
