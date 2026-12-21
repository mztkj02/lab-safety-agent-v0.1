# LabScope 视频拖放与移除/替换行为验证

- 结果：**PASS**
- 分支 / HEAD：`1218noon` / `e423f21a1e207ebcfabb9e8ea2e28d44265d95bb`
- 浏览器：Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/159.0.0.0 Safari/537.36 Edg/159.0.0.0
- 页面：`file:///D:/XHHinfo/projects/lab-safety-agent-v0.1/ui/index.html`
- 方法：真实 Edge headless，通过 CDP 在页面上下文构造 `video/mp4` File、调用 `setFile` 并 dispatch 可冒泡的 `DragEvent('drop')`；未修改 UI、tests 或 app/src，未调用模型/API。

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| 直接 setFile 视频 | PASS | 调用 1 次；state=direct-video.mp4 (video/mp4)；预览 <video> |
| 视频 drop | PASS | 调用 1 次；defaultPrevented=true；state=dropped-video.mp4 (video/mp4)；预览 <video> |
| resetFileSelection | PASS | file=null；previewUrl=null；dropzone tabIndex=0、focused=true；fileBar hidden=true |
| 重置后 setFile PNG | PASS | 调用 1 次；state=replacement.png (image/png)；预览 <img> |

## 双方确认

- ui-video-drop：视频直接选择、拖放、移除后重置及 PNG 再选择均按上述浏览器证据判定。
- server-api-negative：等待回执“上传路径兼容仍成立”。
