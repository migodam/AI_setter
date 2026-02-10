# 系统 API 合约与核心数据结构 (V1.0)

## 1. 简介

本文档定义了“AI 出题与答案生成软件系统”的核心数据结构和 API 接口合约。它是系统所有模块（前端 UI、后端引擎、生成 Agent）之间通信的唯一标准。所有开发工作都应严格遵守此合约。

## 2. 认证 (Authentication)

所有需要认证的 API 端点都必须在 HTTP 请求头中包含 `Authorization` 字段。认证方式为 `Bearer Token`。

**示例:**
`Authorization: Bearer <your_jwt_token_here>`

## 3. 核心数据结构 (Core Data Schemas)

以下是系统中核心业务对象的 JSON Schema 定义。

### 3.1. KnowledgePoint (知识点)

结构化的知识点对象。

```json
{
  "id": "string", // 知识点的唯一标识符, e.g., "math-k-001"
  "name": "string", // 知识点的名称, e.g., "函数单调性"
  "subject": "string" // 所属学科, e.g., "高中数学"
}
```

### 3.2. Question (题目)

题目对象是系统的核心。不同题型在 `properties` 字段上有所区别。

**基础结构 (Base Question):**
```json
{
  "id": "string", // 题目的全局唯一ID (UUID)
  "question_type": "string", // 题型枚举值, 见 3.3
  "stem": "string", // 题干 (支持 Markdown)
  "knowledge_points": [ // 关联的知识点列表
    {
      "$ref": "#/schemas/KnowledgePoint"
    }
  ],
  "answer": "object", // 答案对象，结构取决于题型
  "analysis": { // 题目解析
    "stem": "string", // 解析文本 (支持 Markdown)
    "steps": ["string"] // (可选) 分步解析
  },
  "created_by": "string" // 创建用户的 user_id
}
```

**单选题 (SINGLE_CHOICE) 的 `answer` 结构:**
```json
{
  "options": [ // 选项列表
    { "key": "A", "value": "string" },
    { "key": "B", "value": "string" },
    { "key": "C", "value": "string" },
    { "key": "D", "value": "string" }
  ],
  "correct_key": "string" // 正确选项的 key, e.g., "A"
}
```

**大题 (ESSAY) 的 `answer` 结构:**
```json
{
  "reference_answer": "string" // 参考答案文本 (支持 Markdown)
}
```
*(其他题型如多选、填空将遵循类似模式)*

### 3.3. QuestionType (题型枚举)

`question_type` 字段的允许值：
- `SINGLE_CHOICE`: 单选题
- `MULTIPLE_CHOICE`: 多选题
- `FILL_IN_THE_BLANK`: 填空题
- `ESSAY`: 解答题/大题

### 3.4. Paper (试卷)

试卷是题目的集合。

```json
{
  "id": "string", // 试卷的全局唯一ID (UUID)
  "title": "string", // 试卷标题
  "questions": [ // 题目 ID 列表
    "string" // Question ID
  ],
  "created_by": "string" // 创建用户的 user_id
}
```

### 3.5. APIError (错误响应)

所有 API 错误都应返回此结构的响应体。

```json
{
  "error_code": "string", // 内部错误码
  "message": "string" // 人类可读的错误信息
}
```

## 4. API 端点 (API Endpoints)

### 4.1. 试卷生成 (Paper Generation)

#### `POST /papers`

发起一个异步的试卷生成请求。这是教师出题流程的入口。

**Request Body:**
```json
{
  "title": "string", // 试卷标题, e.g., "高二数学上学期期中测试"
  "generation_config": [ // 生成配置，每个元素代表一类题目的生成需求
    {
      "question_type": "SINGLE_CHOICE",
      "knowledge_point_ids": ["math-k-001", "math-k-002"],
      "count": 5, // 需要生成的题目数量
      "difficulty": { // 难度参数
        "expected_value": 3.0, // 期望值 (1-5)
        "variance": 1.0     // 方差
      }
    },
    {
      "question_type": "ESSAY",
      "knowledge_point_ids": ["math-k-003"],
      "count": 2,
      "difficulty": {
        "expected_value": 4.0,
        "variance": 0.5
      }
    }
  ]
}
```

**Success Response (202 Accepted):**
服务端已接受请求，开始在后台生成。返回一个任务 ID，用于后续查询状态和结果。
```json
{
  "task_id": "string", // 异步任务ID
  "status_check_url": "/tasks/{task_id}" // 查询状态的URL
}
```

### 4.2. 试卷与题目查询 (Querying Papers & Questions)

#### `GET /papers/{paper_id}`

获取一份已生成试卷的完整信息。

**Success Response (200 OK):**
```json
{
  "id": "string",
  "title": "string",
  "questions": [ // 包含完整的题目对象，而不仅仅是 ID
    {
      "$ref": "#/schemas/Question"
    }
  ],
  "created_by": "string"
}
```

#### `GET /questions/{question_id}`

获取单个题目的详细信息。

**Success Response (200 OK):**
返回一个完整的 `Question` 对象。

### 4.3. 题目修改 (Question Modification)

#### `PUT /questions/{question_id}`

在应用内对生成的题目进行修改和迭代。

**Request Body:**
一个完整的、被修改后的 `Question` 对象。
```json
{
  // 完整的 Question 结构
  "id": "{question_id}",
  "question_type": "SINGLE_CHOICE",
  "stem": "这是修改后的新题干...",
  // ... 其他字段
}
```

**Success Response (200 OK):**
返回更新后的 `Question` 对象。

---
**架构师注:** 这份合约为 V1.0 版本，定义了 MVP 的核心流程。后续的澄清交互、版本管理、导出等功能，将在此基础上增加新的数据结构和 API 端点。
---
