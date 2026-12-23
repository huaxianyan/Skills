# 凭据与私钥

### 私钥只能被直接使用

允许的做法：让 SSH 客户端、Git、`scp`、`rsync -e ssh`、`ssh-agent` 拿着私钥去连接和传输。密钥材料全程留在文件里，由工具自己读。

不允许的做法：读取、解密、复制、打印、比对、备份私钥内容。`cat`、`head`、`xxd`、`strings`、`openssl rsa`、`ssh-keygen -y` 读私钥都在禁止之列，哪怕只是想确认格式。这类命令一旦执行，密钥材料就进入了会话记录，等同泄露。

确认私钥能不能用，用连接本身验证，不要去看密钥：

```bash
ssh -o BatchMode=yes -o ConnectTimeout=5 <host> true
```

确认连接走的是哪把钥匙、哪个代理，只看配置与远端：

```bash
grep -nE '^(Host|HostName|IdentityFile|ProxyJump|ProxyCommand)' ~/.ssh/config
git remote -v
```

私钥口令由用户本人输入。不代填、不写进脚本、不放进环境变量文件，也不让 `ssh` 之外的工具接触它。

### GitHub 与远端访问走 SSH

连 GitHub 的仓库操作（`git clone`、`fetch`、`pull`、`push`、推标签）一律用 `git` 加 SSH 远端 `git@github.com:<owner>/<repo>.git`。要访问 GitHub 不等于要 token：私钥已经在 `~/.ssh` 里，让它生效就行，不要回头问用户要凭据，也不要重新生成密钥或改用 HTTPS。

私钥放在 `~/.ssh` 下的默认文件名（`id_rsa`、`id_ed25519`）。要区分多个身份时在 `~/.ssh/config` 里用 `IdentityFile` 指定；不把密钥挪到项目目录，不放 `.env`，不写进脚本。

`gh` 留给只有 API 才能做的事：读写 Release 与资产、Actions 运行与日志、Secrets、PR 与 Issue、跨仓库查询。它通常已是登录状态（系统 keyring），不必再让用户登录一次。

接手已有仓库先看远端用的是哪种协议，不是 SSH 就改一次：

```bash
# 期望输出 git@github.com:<owner>/<repo>.git
git remote get-url origin
git remote set-url origin git@github.com:<owner>/<repo>.git
# 返回 Hi <账号>! You've successfully authenticated 即通；该命令退出码为 1，属正常
ssh -o BatchMode=yes -o ConnectTimeout=5 -T git@github.com
```

这个检查只发连接，不碰密钥。上一节的读取禁令照旧：私钥只让 `ssh` 与 `git` 自己读。

### 其他凭据同理

API token、证书私钥、keystore 口令、数据库密码、云厂商密钥都属于同一类东西。要引用它们时走既有通道：环境变量、`.env`、`git credential.helper`、`gh auth`、系统 keyring。命令里不出现明文，日志里不出现明文。

### 读文件前先确认

读服务器或仓库里的配置文件之前，先看文件名、大小和目录，判断它是否可能装凭据。确认过再读全文。

有一条真实教训值得记住：为了确认 TLS 复用形态，直接 `cat` 了含 DNS API token 的配置，token 进入会话记录，最后只能轮换。代价和收益完全不成比例，而那次想确认的信息，`grep` 一两行就能拿到。

### 已经泄露时

- 立即告知用户，说明读了什么文件、为什么会读到、后果是什么，并建议轮换。
- 不在回复里复述凭据明文，也不把明文写进任何文档或提交。
- 记录事故时写清机制和影响，不抄凭据本身。

### 提交前自查

```bash
git diff --cached | grep -nE 'BEGIN [A-Z ]*PRIVATE KEY|ghp_|github_pat_|xox[baprs]-|AKIA[0-9A-Z]{16}'
```

命中就停下来处理，不要先提交再想办法。
