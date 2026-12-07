# libiqonlivers

IQ Online Studio 的通用版本查询库。客户端实现位于 res/，采用 MIT License。

支持 C++、C#、Python、JavaScript、Dart、Java、Kotlin、Go、PowerShell、CMD 和 POSIX Shell。可获取原始 JSON、解析 JSON、读取任意字段、读取字段 TXT，并按统一规则检查更新。

- 开发者规范：standard.md
- 语言实现：res/
- 许可证：LICENSE

当前默认数据源按顺序尝试：

1. https://iqonli.com/vers
2. https://iqonlivers.onrender.com
3. https://raw.githubusercontent.com/iqonli/vers/main
4. https://cdn.jsdelivr.net/gh/iqonli/vers@main
5. https://iqonli.github.io/vers

可在创建客户端时传入自己的数据源列表。请求串行执行；一个源返回有效数据后立即停止。有效数据即使版本较旧或无法完成版本比较，也不会触发源切换。

所有库文件均位于 res/。各语言依赖、调用方式、JSON 协议和比较规则见 standard.md。


CI：每种语言均有独立 GitHub Actions 工作流，使用本地 HTTP 测试服务执行编译与功能验证。查看 [Actions](https://github.com/iqonli/vers/actions)。
