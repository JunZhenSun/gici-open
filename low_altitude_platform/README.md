# 低空管控平台（演示版）

这是一个轻量级演示系统，提供：

- 飞行计划提交
- 飞行计划状态审批（pending / approved / rejected）
- 地理围栏展示

## 运行

```bash
cd low_altitude_platform
python3 server.py
```

打开浏览器访问：

- <http://localhost:8088>

## API 示例

健康检查：

```bash
curl http://localhost:8088/api/health
```

查询飞行计划：

```bash
curl http://localhost:8088/api/flight-plans
```

创建飞行计划：

```bash
curl -X POST http://localhost:8088/api/flight-plans \
  -H 'Content-Type: application/json' \
  -d '{"drone_id":"UAV-8888","operator":"测试队","altitude_limit":100,"area_name":"城市通航试验区"}'
```
