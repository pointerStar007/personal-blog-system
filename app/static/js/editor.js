(() => {
  const previewBtn = document.getElementById("preview_btn");
  const bodyRaw = document.getElementById("body_raw");
  const formatSel = document.getElementById("content_format");
  const previewBox = document.getElementById("preview_html");
  const uploadForm = document.getElementById("media_upload_form");
  const uploadResult = document.getElementById("upload_result");

  if (previewBtn && bodyRaw && formatSel && previewBox) {
    previewBtn.addEventListener("click", async () => {
      const csrf = previewBtn.dataset.csrf || "";
      const form = new FormData();
      form.append("csrf_token", csrf);
      form.append("body_raw", bodyRaw.value);
      form.append("content_format", formatSel.value);
      const res = await fetch("/posts/preview", { method: "POST", body: form });
      if (!res.ok) {
        previewBox.innerHTML = "<p class='error'>预览失败，请检查输入内容。</p>";
        return;
      }
      const data = await res.json();
      previewBox.innerHTML = data.content_html || "";
    });
  }

  if (uploadForm && uploadResult) {
    uploadForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const formData = new FormData(uploadForm);
      const res = await fetch("/posts/admin/media/upload", {
        method: "POST",
        body: formData,
      });
      if (!res.ok) {
        uploadResult.textContent = "上传失败，请检查格式或大小限制。";
        return;
      }
      const data = await res.json();
      const snippet =
        data.kind === "image"
          ? `<img src="${data.url}" alt="${data.alt_text || ""}" loading="lazy">`
          : `<video src="${data.url}" controls></video>`;
      uploadResult.innerHTML = `<p>上传成功: ${data.url}</p><code>${snippet}</code>`;
    });
  }
})();

