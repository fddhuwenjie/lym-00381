# JSON-RPC 2.0 服务 API 文档

## 概述

本服务严格遵循 [JSON-RPC 2.0 规范](https://www.jsonrpc.org/specification) 实现，提供单请求、批量请求、通知、错误码等完整功能。

- **服务端点**: `POST /rpc`
- **内容类型**: `application/json`
- **服务版本**: 2.0

## 协议基础

### 请求格式

```json
{
  "jsonrpc": "2.0",
  "method": "method.name",
  "params": {"key": "value"},
  "id": 1
}
```

### 响应格式（成功）

```json
{
  "jsonrpc": "2.0",
  "result": <any>,
  "id": 1
}
```

### 响应格式（错误）

```json
{
  "jsonrpc": "2.0",
  "error": {
    "code": -32601,
    "message": "Method not found",
    "data": "optional details"
  },
  "id": 1
}
```

### 标准错误码

| 错误码 | 含义 | 说明 |
|--------|------|------|
| -32700 | Parse error | JSON 解析失败 |
| -32600 | Invalid Request | 请求格式不符合规范 |
| -32601 | Method not found | 方法不存在 |
| -32602 | Invalid params | 参数无效或缺失 |
| -32603 | Internal error | 服务器内部错误 |
| -32000 | Server error | 自定义错误（限流等） |

## 中间件

### 日志中间件

所有请求会记录 method、id、params 和执行耗时，使用 Python logging 输出。

### 限流中间件

- 基于客户端 IP 限流
- 限制：**10 次/秒**
- 超出返回错误码 `-32000`，消息 `"Rate limit exceeded"`

### Schema 校验中间件

所有方法参数使用 jsonschema 校验，校验失败返回 `-32602`，消息包含具体字段和错误信息。

---

## 方法集

### 1. 数学运算 (math.*)

#### math.add — 加法

**参数（按名称）**:
```json
{"a": <number>, "b": <number>}
```

**参数（按位置）**:
```json
[<number>, <number>]
```

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"math.add","params":{"a":1,"b":2},"id":1}'
```

**响应**:
```json
{"jsonrpc":"2.0","result":3,"id":1}
```

---

#### math.sub — 减法

**参数**: 同 `math.add`

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"math.sub","params":[10,3],"id":2}'
```

**响应**:
```json
{"jsonrpc":"2.0","result":7,"id":2}
```

---

#### math.mul — 乘法

**参数**: 同 `math.add`

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"math.mul","params":{"a":4,"b":5},"id":3}'
```

**响应**:
```json
{"jsonrpc":"2.0","result":20,"id":3}
```

---

#### math.div — 除法

**参数**: 同 `math.add`，`b` 不能为 0

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"math.div","params":[20,4],"id":4}'
```

**响应**:
```json
{"jsonrpc":"2.0","result":5.0,"id":4}
```

---

### 2. 字符串操作 (string.*)

#### string.concat — 字符串拼接

**参数（按名称）**:
```json
{"strings": ["hello", "world"], "separator": " "}
```

**参数（按位置）**:
```json
[["hello", "world"], " "]
```

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"string.concat","params":{"strings":["Hello","World"],"separator":"-"},"id":1}'
```

**响应**:
```json
{"jsonrpc":"2.0","result":"Hello-World","id":1}
```

---

#### string.upper — 转大写

**参数**:
```json
{"text": "hello"}  或  ["hello"]
```

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"string.upper","params":{"text":"hello"},"id":2}'
```

**响应**:
```json
{"jsonrpc":"2.0","result":"HELLO","id":2}
```

---

#### string.lower — 转小写

**参数**: 同 `string.upper`

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"string.lower","params":["HELLO"],"id":3}'
```

**响应**:
```json
{"jsonrpc":"2.0","result":"hello","id":3}
```

---

### 3. 文件系统操作 (fs.*)

#### fs.list — 列出目录内容

**安全限制**: 只能访问 `public/` 白名单目录，禁止 `../` 越权访问

**参数（按名称）**:
```json
{"path": ".", "recursive": false}
```

**参数（按位置）**:
```json
[".", false]
```

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"fs.list","params":{"path":"."},"id":1}'
```

**响应**:
```json
{
  "jsonrpc": "2.0",
  "result": [
    {"name": "subdir", "type": "directory", "size": 0},
    {"name": "readme.txt", "type": "file", "size": 123}
  ],
  "id": 1
}
```

**越权访问示例**（会被拒绝）:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"fs.list","params":{"path":"../etc"},"id":2}'
```

**响应**:
```json
{
  "jsonrpc":"2.0",
  "error":{"code":-32602,"message":"Access denied: path '../etc' is outside allowed root"},
  "id":2
}
```

---

### 4. 时间操作 (time.*)

#### time.now — 获取当前时间

**参数（按名称）**:
```json
{"timezone": "Asia/Shanghai", "format": "%Y-%m-%d %H:%M:%S"}
```

**参数（按位置）**:
```json
["Asia/Shanghai", "%Y-%m-%d %H:%M:%S"]
```

**示例 curl（默认 UTC）**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"time.now","id":1}'
```

**响应**:
```json
{
  "jsonrpc": "2.0",
  "result": {
    "iso": "2026-06-11T12:00:00+00:00",
    "timestamp": 1781169600.0,
    "timezone": "UTC"
  },
  "id": 1
}
```

**指定时区和格式**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"time.now","params":{"timezone":"Asia/Shanghai","format":"%Y-%m-%d %H:%M:%S"},"id":2}'
```

**响应**:
```json
{"jsonrpc":"2.0","result":"2026-06-11 20:00:00","id":2}
```

---

### 5. 用户管理 (user.*) — CRUD

#### user.create — 创建用户

**参数（按名称）**:
```json
{"name": "Alice", "email": "alice@example.com", "age": 25}
```

**参数（按位置）**:
```json
["Alice", "alice@example.com", 25]
```

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"user.create","params":{"name":"Alice","email":"alice@example.com","age":25},"id":1}'
```

**响应**:
```json
{
  "jsonrpc":"2.0",
  "result":{"id":1,"name":"Alice","email":"alice@example.com","age":25},
  "id":1
}
```

---

#### user.get — 获取用户

**参数**:
```json
{"id": 1}  或  [1]
```

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"user.get","params":{"id":1},"id":2}'
```

**响应**:
```json
{
  "jsonrpc":"2.0",
  "result":{"id":1,"name":"Alice","email":"alice@example.com","age":25},
  "id":2
}
```

---

#### user.update — 更新用户

**参数（按名称）**:
```json
{"id": 1, "name": "Alice Smith", "age": 26}
```

**参数（按位置）**:
```json
[1, {"name": "Alice Smith", "age": 26}]
```

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"user.update","params":{"id":1,"name":"Alice Smith","age":26},"id":3}'
```

**响应**:
```json
{
  "jsonrpc":"2.0",
  "result":{"id":1,"name":"Alice Smith","email":"alice@example.com","age":26},
  "id":3
}
```

---

#### user.delete — 删除用户

**参数**:
```json
{"id": 1}  或  [1]
```

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"user.delete","params":{"id":1},"id":4}'
```

**响应**:
```json
{"jsonrpc":"2.0","result":{"deleted":true,"id":1},"id":4}
```

---

#### user.list — 列出用户

**参数（按名称）**:
```json
{"limit": 10, "offset": 0}
```

**参数（按位置）**:
```json
[10, 0]
```

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"user.list","params":{"limit":5,"offset":0},"id":5}'
```

**响应**:
```json
{
  "jsonrpc":"2.0",
  "result":{"total":2,"items":[{"id":1,...},{"id":2,...}]},
  "id":5
}
```

---

## 高级特性

### 批量请求 (Batch)

将多个请求放入数组中发送，服务端会保持顺序返回响应数组。通知（无 `id`）不会出现在响应中。

**示例 curl**:
```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '[
    {"jsonrpc":"2.0","method":"math.add","params":[1,2],"id":1},
    {"jsonrpc":"2.0","method":"math.sub","params":[10,3],"id":2},
    {"jsonrpc":"2.0","method":"string.upper","params":{"text":"notify-test"}},
    {"jsonrpc":"2.0","method":"math.mul","params":[4,5],"id":4}
  ]'
```

**响应**（3 项，通知项已过滤）:
```json
[
  {"jsonrpc":"2.0","result":3,"id":1},
  {"jsonrpc":"2.0","result":7,"id":2},
  {"jsonrpc":"2.0","result":20,"id":4}
]
```

### 通知 (Notification)

请求中省略 `id` 字段即为通知，服务端不返回响应（HTTP 204 No Content）。

**示例 curl**:
```bash
curl -v -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"string.upper","params":{"text":"silent"}}'
```

**响应**: HTTP 204，无响应体

### 辅助端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/rpc/methods` | GET | 列出所有可用方法名 |

**示例**:
```bash
curl http://localhost:5000/health
# {"status":"ok","service":"jsonrpc-server"}

curl http://localhost:5000/rpc/methods
# {"jsonrpc":"2.0","result":["fs.list","math.add","math.div","math.mul","math.sub","string.concat","string.lower","string.upper","time.now","user.create","user.delete","user.get","user.list","user.update"],"id":null}
```

---

## 错误处理示例

### 方法不存在 (-32601)

```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"unknown","id":1}'
```

**响应**:
```json
{"jsonrpc":"2.0","error":{"code":-32601,"message":"Method 'unknown' not found"},"id":1}
```

### 参数类型错误 (-32602)

```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"math.add","params":{"a":"not_a_number","b":2},"id":1}'
```

**响应**:
```json
{
  "jsonrpc":"2.0",
  "error":{
    "code":-32602,
    "message":"Field 'a': 'not_a_number' is not of type 'number'",
    "data":{"field":"a","validator":"type","message":"'not_a_number' is not of type 'number'"}
  },
  "id":1
}
```

### JSON 解析错误 (-32700)

```bash
curl -X POST http://localhost:5000/rpc \
  -H "Content-Type: application/json" \
  -d 'this is not json'
```

**响应**:
```json
{"jsonrpc":"2.0","error":{"code":-32700,"message":"Invalid JSON"},"id":null}
```

### 限流超出 (-32000)

1 秒内发送 11 次请求，第 11 次会返回：

```json
{
  "jsonrpc":"2.0",
  "error":{
    "code":-32000,
    "message":"Rate limit exceeded: max 10 requests per 1 second(s)"
  },
  "id":11
}
```

---

## 启动服务

```bash
# 安装依赖
pip install -r requirements.txt

# 启动服务
python server.py
```

服务默认监听 `0.0.0.0:5000`。
