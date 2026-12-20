# ios-only.patch — 分片

`ios-only.patch`（22.8 MB）被切成 60 片 base64 文本，每片 400,000 原始字节。

## 还原

```bash
python3 restore.py            # 在 parts/ 下运行，输出 ../ios-only.patch
# 或
cat part-*.b64 | base64 -d > ../ios-only.patch
```

校验（SHA-256）：

```
ecb1a0773d7c07b37715c76360bb0724c8ebdfd22804cf1b9bf18a126241171d
```

## 为什么是分片

GitHub Contents API 单文件上限 1 MB（base64 后 1.33 MB）。每片 base64 约 533 KB，
一次 API 调用即可提交。
