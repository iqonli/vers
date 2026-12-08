# libiqonlivers

MIT 许可的多语言版本查询库。获取原始 JSON、读取任意字段、读取纯文本字段，并按统一规则比较版本。

实现全部位于 [`lib/`](lib/)，支持 C++、C#、Python、JavaScript、Dart、Java、Kotlin、Go、PowerShell、CMD 和 POSIX Shell。

Python：将 `lib/python/vers.py` 放入项目。

```python
import json
from pathlib import Path
from vers import VersClient

sources = json.loads(Path("lib/sources.json").read_text(encoding="utf-8"))["GLOBAL"]
client = VersClient(sources=sources)
record = client.get_app("demo")
raw = client.get_raw_app("demo")
result = client.check('{"schemaVer":1,"app":"demo","verCode":12}')
print(result["status"])
```

JavaScript（Node.js，在项目根目录运行）：

```javascript
const { VersClient } = require("./lib/javascript/vers.js");
const sources = require("./lib/sources.json").GLOBAL;
const client = new VersClient({ sources });
async function main() {
  const result = await client.check('{"schemaVer":1,"app":"demo","verCode":12}');
  console.log(result.status);
}
main().catch(console.error);
```

源只维护在 [`lib/sources.json`](lib/sources.json)，提供 `GLOBAL`、`CN` 两组排序，调用者选择后传入客户端。库默认无源，支持追加、完全替换源及自定义超时。更新清单无需修改各语言实现；运行中的客户端需重新读取。浏览器可用 `fetch` 读取清单并选择相应数组。

| 排序 | 请求顺序 |
|---|---|
| GLOBAL | GitHub Raw → Cloudflare Workers → GitHub 镜像 → Render → Neocities → Nekoweb |
| CN | Render → GitHub 镜像 → Cloudflare Workers → Neocities → Nekoweb → GitHub Raw |

Netlify 镜像暂时停用：[https://iqonlivers.netlify.app](https://iqonlivers.netlify.app)。由于本计费周期的 Credits 已用尽，Netlify 已暂停生产部署；现有已发布站点仍可访问，但不会随版本数据库更新。该地址已从 `GLOBAL`、`CN` 源列表中移除，也不再参与源检测。保留 `netlify.toml` 和站点地址，供日后恢复后重新启用。

GitHub 镜像顺序：`gh-proxy.org`、`ghproxy.net`、`edgeone.gh-proxy.org`、`ghfast.top`、`gh.catmak.name`、`wget.la`、`g.blfrp.cn`。这是配置顺序，不保证各网络下的可用性或速度。

## 维护与发布

直接在 GitHub 网页维护 [`a/`](a/) 下的单 App JSON：ezCD 更新时编辑 `a/ezcd.json`；新建 ktoo 时新增 `a/ktoo.json`，填写 `schemaVer: 1`、`app: "ktoo"` 及版本字段。文件名须与 `app` 一致，提交到 `main` 即可。删除 App 时删除对应 JSON。

[Build version database](https://github.com/iqonli/vers/actions/workflows/build-database.yml) 自动合并 `a/all.json`，更新字段 TXT 和分发配置，清理失效的字段及 App 目录；内容未变则不提交。生成成功后才触发 [Publish Nekoweb and Neocities](https://github.com/iqonli/vers/actions/workflows/publish-mirrors.yml)，通过 API 同步两个站点的 `/vers/`，清理该目录中的过期文件，保留站点主页。Secrets 使用 `NEKOWEB_API_KEY`、`NEOCITIES_API_KEY`。两个工作流也可手动运行。

`all.json` 和字段 TXT 由工作流生成，无需手改。原合并文件 `vers.json` 已更名；今后 `a/vers.json` 只代表名为 `vers` 的 App。Render 和 Workers 的发布目录统一为 `a/`；已有 Render 服务需应用 `render.yaml` 中的构建、发布目录及响应头设置。

[Check source connections](https://github.com/iqonli/vers/actions/workflows/check-sources.yml) 手动获取各源的 `all.json` 并校验格式，生成含延迟、HTTP 状态及网络错误原因的 `source-report.md` 构建产物。测量来自 Actions runner，不代表手机所在网络。

[Test source propagation](https://github.com/iqonli/vers/actions/workflows/source-propagation-test.yml) 在 Nekoweb 发布 job 成功后启动：每 60 秒独立发起一轮 GLOBAL 源测试，最多持续 15 分钟；每轮直接获取各源的 `ezcd.json` 和 `all.json` 响应正文，与唯一权威的 GitHub Raw 内容逐字节比较。所有可访问镜像返回的文件内容均一致时提前停止。每轮构建产物包含实际响应正文、HTTP 状态、响应长度、SHA-256 和比较结果，另有调度日志记录每轮启动时间。

协议、接口及依赖见 [`standard.md`](standard.md)。自动化测试见 [Actions](https://github.com/iqonli/vers/actions)。
