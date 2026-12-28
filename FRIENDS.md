# 友链同步

在 Issue #44 留下名字、链接和描述。只有仓库所有者给该条评论点了 ❤️ 才会收录，代填的评论也一样。取消 ❤️ 后，下次同步会移除该条记录。定时任务每 6 小时运行一次，也可以手动运行 Generate GitBlog README。仅点表情不会立即触发评论事件。

同一份审核结果生成 Issue 表格、README 和 friends/index.json。代填的两条历史记录使用 friend_avatars.py 里的账号映射，其他代填记录默认用首字母。普通申请使用评论者的 GitHub 账号。

- friends/index.json 的 version 为 1，每条记录包含 name、link、desc 和 avatar。avatar 为同目录下的 WebP 文件名，缺图时为 null。
- friends/checks.json 按 GitHub 账号 ID 记录上次成功检查时间。满 30 天后在下一次同步时检查，失败后继续使用旧图，下次同步重试。
- 文件名包含 WebP 内容的 SHA-256 前 20 位。图片未变时地址保持不变。前端构建只需读取清单和对应文件。

先合并本仓库的修改，确认 master 分支已有清单和图片，再合并展示仓库的修改。回退时顺序相反。
