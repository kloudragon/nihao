项目定位

- 面向“AI对话增强”的网站，解决失忆与方向偏离，通过“历史对话可编辑 + 重要性标记 + 知识库管理”实现可控记忆与检索增强
- 支持用户与 AI 的每条消息设置重要性 1–30，并在对话时按重要性结合语义进行检索融合
核心功能

- 对话交互
  - 动态调用 DeepSeek（默认使用环境变量，无需手填）
  - 侧栏会话管理、开始新对话、删除会话（包含确认提示）
  - 消息气泡左右分栏（你右侧/AI左侧），每条消息可编辑、设置重要性、写入知识库、对用户消息重生成
- 知识库管理
  - 创建、列表、删除（确认提示）
  - 将全会话构建为知识库整体
  - 上传文档（docx/pdf/txt/md）解析为片段入库；页面内联编辑与删除知识项
  - 检索支持模糊匹配（中英文兼容）与重要性加权；默认范围 1–30
技术栈

- 后端：FastAPI + Uvicorn
- 前端：原生 HTML/CSS/JS（静态资源挂载 /ui ）
- 检索存储：轻量 JSON 文件式向量替代，实现模糊检索与重要性加权（可平滑替换为 Chroma）
检索与记忆机制

- 令牌化：英文/数字词 + 中文单字混合；子串命中加权，结合 Jaccard 相似度
- 排序得分：语义相似度与子串加权构成 70%，重要性占 30%
- 对话融合：按分数与重要性排序选取上文，避免关键记忆被稀释
关键接口

- 健康与首页
  - GET /health 返回状态（backend/app.py:18）
  - GET / 重定向聊天页（backend/app.py:24）
- 对话与会话
  - POST /chat/invoke 发送消息并RAG检索（backend/chat.py:45）
  - POST /chat/regenerate 针对指定用户消息重生成（backend/chat.py:64）
  - POST /chat/message 新增消息（backend/chat.py:52）
  - PATCH /chat/{session_id}/messages/{message_id} 编辑消息/重要性（backend/chat.py:56）
  - GET /chat/{session_id}/messages 列出会话消息（backend/chat.py:60）
  - GET /chat/sessions 列出会话列表（backend/chat.py:66）
  - POST /chat/session 创建会话（backend/chat.py:71）
  - DELETE /chat/session/{session_id} 删除会话（backend/chat.py:83）
- 知识库
  - POST /kb/create 创建知识库（backend/kb.py:16）
  - GET /kb/list 列出知识库（backend/kb.py:34）
  - DELETE /kb/delete?kb_id=xxx 删除知识库（backend/kb.py:94）
  - POST /kb/build 汇总所有会话构建知识库（backend/kb.py:55）
  - POST /kb/upsert 写入指定消息或直接文本项（backend/kb.py:29）
  - GET /kb/items?kb_id=xxx 列出知识项（backend/kb.py:66）
  - PATCH /kb/item/{source_id}?kb_id=xxx&... 更新知识项（backend/kb.py:72）
  - DELETE /kb/item/{source_id}?kb_id=xxx 删除知识项（backend/kb.py:78）
  - POST /kb/search 模糊检索（backend/kb.py:55）
  - POST /kb/upload_b64 上传文档Base64并解析入库（backend/kb.py:148）
前端页面

- 聊天页 /ui/chat.html
  - 左栏：品牌、开始新对话、知识库管理入口、按今天/昨天/7天内/更早分组的会话列表；支持删除确认
  - 主区：消息气泡流；每条消息“编辑/重要性/写入知识库/重生成”
  - 输入区：底部输入框、知识库选择与“最小/最大重要性”阈值
- 知识库页 /ui/kb.html
  - 顶部：选择/新建/删除知识库（删除确认）
  - 检索：关键词、默认重要性 1–30
  - 上传：docx/pdf/txt/md，以 Base64 JSON 发送并解析
  - 列表：知识项摘要、内联编辑与删除
默认配置与安全

- DeepSeek 默认配置
  - DEEPSEEK_API_BASE=https://api.deepseek.com/v1
  - DEEPSEEK_API_KEY=<你的密钥> （只读环境变量，不写入代码）
- CORS 全开以方便页面访问
- 不持久化密钥，不在日志打印密钥
部署与入口

- 本地运行
  - uvicorn backend.app:app --host 127.0.0.1 --port 8000
  - 访问 http://127.0.0.1:8000/ 自动跳转聊天页
- Vercel Serverless
  - 入口： api/index.py 暴露 app
  - 路由与构建： vercel.json
  - 依赖最小化： requirements.txt 仅保留 fastapi 、 uvicorn 、 PyPDF2
文件结构

- 后端
  - backend/app.py 应用与静态挂载、首页重定向
  - backend/chat.py 对话路由与 DeepSeek 调用、上下文融合
  - backend/schemas.py 请求/响应模型
  - backend/storage.py 会话消息存储与编辑
  - backend/vector.py 轻量检索实现与知识项读写
  - backend/kb.py 知识库管理（创建/列表/删除/上传/检索）
- 前端
  - frontend/chat.html 聊天页面
  - frontend/kb.html 知识库页面
  - frontend/style.css 样式
  - frontend/common.js 通用方法与配置读写
- 部署
  - api/index.py Vercel 入口
  - vercel.json 构建与路由配置
  - requirements.txt 精简依赖
  - 数据目录 data/sessions 与 data/kb
交互流程

- 发送消息 → 即时显示临时气泡 → 检索知识库（按阈值与相似度排序）→ 调用 DeepSeek → 刷新为真实历史
- 编辑/重要性设置 → 更新后影响后续检索与上下文选取
- 将消息写入知识库 → 下次检索优先召回高重要性且相似的项
可选扩展

- 切换为向量库（Chroma）与高质量嵌入
- 消息操作改为图标化，支持复制/引用/点赞
- 会话重命名、置顶、批量删除与回收站
- 静态资源迁移到 CDN 与更丰富主题样式
