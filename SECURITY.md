# 安全策略 · Security Policy

## 支持版本 · Supported versions

安全修复只面向默认分支 `main` 与最新 `1.0.x` 发行版。旧版本与个人修改副本不保证获得修复。

Security fixes target the default `main` branch and the latest `1.0.x` release. Older versions and customized copies are not guaranteed to receive fixes.

| 版本 / Version | 支持 / Supported |
| --- | --- |
| `main` / `1.0.x` | :white_check_mark: |
| `< 1.0` | :x: |

## 报告漏洞 · Reporting a vulnerability

**请不要在公开 Issue、Discussion、PR 或截图中披露漏洞细节。**  
**Please do not disclose vulnerability details in public issues, discussions, pull requests or screenshots.**

优先使用 GitHub 的私下漏洞报告：打开本仓库的 **Security** 标签页 → **Report a vulnerability**。  
Preferred: use GitHub private vulnerability reporting — open this repository's **Security** tab and click **Report a vulnerability**.

如果该入口不可用，请通过维护者 GitHub 主页 <https://github.com/Rainycrew> 所列方式私下联系；不要先公开发布利用细节。  
If the button is unavailable, contact the maintainer privately through the options on <https://github.com/Rainycrew>; do not post exploit details publicly first.

### 报告中可以包含什么 · What to include

- 受影响的文件、路由、版本或提交哈希。 / Affected file, route, version or commit SHA.
- 攻击者能做什么、需要什么前提条件。 / What an attacker can do and the preconditions.
- 最小复现步骤或 PoC（如方便）。 / Minimal reproduction or proof of concept, if available.
- 你观察到的实际影响；不需要提供可用的完整利用代码。 / Observed impact; a fully working exploit is not required.

请只在报告里提供**你自己的**测试数据；不要包含真实管理员口令、真实用户信息、生产数据库、SMTP 凭据或第三方隐私。  
Only include **your own** test data. Do not include real admin tokens, real user data, production databases, SMTP credentials or third-party private information.

## 适用范围 · Scope

本策略适用于：

- Python/Flask 自托管应用的权限校验、后台口令、只读隔离、上传校验、SQL/模板注入与文件访问问题。
- 公开页面的前端脚本问题（例如 XSS、敏感信息泄露）。
- GitHub Pages 上的静态只读演示只是虚构数据的静态快照，不连接后端、不接收写请求；GitHub 基础设施本身的问题请报告给 GitHub。

以下通常不属于本项目修复范围：已由 GitHub 或浏览器处理的漏洞、需要攻击者已拥有管理员口令或主机访问权限的本地配置问题、用默认示例口令部署到公网的用户环境，以及单纯缺少安全响应头且没有实际影响的报告。欢迎先私下询问。

## 处理方式 · What to expect

这是志愿者维护的个人项目，我们会在合理时间内确认并尽力修复，但无法承诺固定的 SLA。修复发布前请保持细节非公开；修复发布后欢迎你协助确认。如希望署名，可在报告中说明。

This is a volunteer-maintained personal project. We will acknowledge and investigate reports as time allows and coordinate disclosure after a fix is available. No fixed SLA is promised. Credit is available on request.
