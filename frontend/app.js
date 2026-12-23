const state = {
  selectedFile: null,
  apiKey: localStorage.getItem("pdfmate_api_key") || "",
};

const $ = (selector) => document.querySelector(selector);

function headers(extra = {}) {
  return state.apiKey ? { ...extra, "X-API-Key": state.apiKey } : extra;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: headers(options.headers || {}),
  });

  if (response.status === 401) {
    const key = window.prompt("Enter the PDFMate dashboard API key:");
    if (key) {
      state.apiKey = key;
      localStorage.setItem("pdfmate_api_key", key);
      return api(path, options);
    }
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `Request failed (${response.status})`);
  }
  return data;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function formatDate(value) {
  if (!value) return "";
  return new Date(value).toLocaleString();
}

async function loadDashboard() {
  try {
    const [stats, documents, jobs] = await Promise.all([
      api("/api/stats"),
      api("/api/documents"),
      api("/api/jobs"),
    ]);

    $("#statProcessed").textContent = stats.total_pdfs_processed ?? 0;
    $("#statUsers").textContent = stats.active_users ?? 0;
    $("#statDownloads").textContent = stats.downloads ?? 0;
    $("#statWhatsapp").textContent = stats.whatsapp_connected ? "Connected" : "Setup needed";

    $("#documentsList").className = documents.length ? "list" : "list empty";
    $("#documentsList").innerHTML = documents.length
      ? documents.map((document) => `
          <div class="list-item">
            <div>
              <strong>📄 ${escapeHtml(document.filename)}</strong>
              <small>${document.pages} page(s) • ${escapeHtml(document.source)} • ${formatDate(document.created_at)}</small>
            </div>
            <span class="badge">${escapeHtml(document.status)}</span>
          </div>`).join("")
      : "No documents uploaded yet.";

    $("#jobsList").className = jobs.length ? "list" : "list empty";
    $("#jobsList").innerHTML = jobs.length
      ? jobs.slice(0, 8).map((job) => `
          <div class="list-item">
            <div>
              <strong>${escapeHtml(job.instruction)}</strong>
              <small>${escapeHtml(job.action)} • ${formatDate(job.created_at)}</small>
            </div>
            <span class="badge ${job.status === "failed" ? "failed" : ""}">${escapeHtml(job.status)}</span>
          </div>`).join("")
      : "No jobs yet. Process your first PDF.";
  } catch (error) {
    $("#statWhatsapp").textContent = "Offline";
    console.error(error);
  }
}

function setSelectedFile(file) {
  state.selectedFile = file;
  $("#selectedFile").textContent = file
    ? `Selected: ${file.name} (${(file.size / 1024 / 1024).toFixed(2)} MB)`
    : "No file selected";
}

$("#pdfInput").addEventListener("change", (event) => {
  setSelectedFile(event.target.files[0] || null);
});

const dropZone = $("#dropZone");
["dragenter", "dragover"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.add("dragging");
  });
});
["dragleave", "drop"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.remove("dragging");
  });
});
dropZone.addEventListener("drop", (event) => {
  const file = event.dataTransfer.files[0];
  if (file) setSelectedFile(file);
});

document.querySelectorAll("[data-instruction]").forEach((button) => {
  button.addEventListener("click", () => {
    $("#instruction").value = button.dataset.instruction;
    $("#instruction").focus();
  });
});

$("#processButton").addEventListener("click", async () => {
  const result = $("#processResult");
  const instruction = $("#instruction").value.trim();
  result.className = "result";

  if (!state.selectedFile) {
    result.classList.add("error");
    result.textContent = "Please select a PDF first.";
    return;
  }
  if (!instruction) {
    result.classList.add("error");
    result.textContent = "Please write what PDFMate should do.";
    return;
  }

  const button = $("#processButton");
  button.disabled = true;
  button.textContent = "Processing...";
  result.textContent = "Uploading and processing your PDF...";

  try {
    const formData = new FormData();
    formData.append("file", state.selectedFile);
    const document = await api("/api/documents", {
      method: "POST",
      body: formData,
    });

    const job = await api(`/api/documents/${document.id}/process`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ instruction }),
    });

    result.classList.add("success");
    result.innerHTML = job.download_url
      ? `${escapeHtml(job.message || "Done.")}<br><a href="${job.download_url}">Download ${escapeHtml(job.output_name || "result")}</a>`
      : escapeHtml(job.message || "Done.");
    await loadDashboard();
  } catch (error) {
    result.classList.add("error");
    result.textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "Process PDF";
  }
});

$("#refreshButton").addEventListener("click", loadDashboard);

$("#themeToggle").addEventListener("click", () => {
  const html = document.documentElement;
  const nextTheme = html.dataset.theme === "dark" ? "light" : "dark";
  html.dataset.theme = nextTheme;
  $("#themeToggle").textContent = nextTheme === "dark" ? "☀️" : "🌙";
  localStorage.setItem("pdfmate_theme", nextTheme);
});

const savedTheme = localStorage.getItem("pdfmate_theme");
if (savedTheme) {
  document.documentElement.dataset.theme = savedTheme;
  $("#themeToggle").textContent = savedTheme === "dark" ? "☀️" : "🌙";
}

loadDashboard();
