from server import create_tenant, upload_document, query
from server import CreateTenantParams, UploadParams, QueryParams
import base64, json

# 1. 创建租户
res = create_tenant(CreateTenantParams(name="test"))
tenant_name = json.loads(res.content[0].text)["tenant_name"]

# 2. 上传文档
with open("test.txt", "rb") as f:
    b64 = base64.b64encode(f.read()).decode()
res2 = upload_document(UploadParams(
    tenant_id=tenant_name,
    filename="test.txt",
    mime_type="text/plain",
    base64=b64
))
print(res2.content)

# 3. 查询
res3 = query(QueryParams(
    tenant_id=tenant_name,
    question="文档内容是什么？",
    top_k=3
))
print(res3.content[0].text)
