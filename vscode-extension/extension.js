/**
 * Codebase Onboarding Crew VS Code Extension
 */
const vscode = require("vscode");
const http = require("http");
const https = require("https");
const { execSync } = require("child_process");

let currentGuide = null;
let currentJobId = null;

function getApiUrl() {
  const config = vscode.workspace.getConfiguration("onboardingCrew");
  return config.get("apiUrl") || "http://localhost:8000";
}

function getGithubToken() {
  const config = vscode.workspace.getConfiguration("onboardingCrew");
  return config.get("githubToken") || "";
}

function makeRequest(url, method = "GET", payload = null) {
  return new Promise((resolve, reject) => {
    const parsed = new URL(url);
    const client = parsed.protocol === "https:" ? https : http;
    const bodyStr = payload ? JSON.stringify(payload) : null;

    const req = client.request(
      url,
      {
        method,
        headers: {
          "Content-Type": "application/json",
          ...(bodyStr ? { "Content-Length": Buffer.byteLength(bodyStr) } : {}),
        },
      },
      (res) => {
        let data = "";
        res.on("data", (chunk) => (data += chunk));
        res.on("end", () => {
          try {
            const json = JSON.parse(data);
            if (res.statusCode >= 400) {
              reject(new Error(json.detail || `Server error (${res.statusCode})`));
            } else {
              resolve(json);
            }
          } catch (e) {
            resolve(data);
          }
        });
      }
    );

    req.on("error", reject);
    if (bodyStr) req.write(bodyStr);
    req.end();
  });
}

function detectGitRemote() {
  const folders = vscode.workspace.workspaceFolders;
  if (!folders || folders.length === 0) return null;
  const cwd = folders[0].uri.fsPath;
  try {
    const remote = execSync("git config --get remote.origin.url", { cwd })
      .toString()
      .trim();
    if (remote.startsWith("git@github.com:")) {
      const pathPart = remote.replace("git@github.com:", "").replace(/\.git$/, "");
      return `https://github.com/${pathPart}`;
    }
    if (remote.startsWith("https://github.com/")) {
      return remote.replace(/\.git$/, "");
    }
    return remote;
  } catch (e) {
    return null;
  }
}

class OnboardingTreeProvider {
  constructor() {
    this._onDidChangeTreeData = new vscode.EventEmitter();
    this.onDidChangeTreeData = this._onDidChangeTreeData.event;
  }

  refresh() {
    this._onDidChangeTreeData.fire();
  }

  getTreeItem(element) {
    return element;
  }

  getChildren(element) {
    if (!currentGuide) {
      return [
        new vscode.TreeItem(
          "No guide loaded. Run 'Analyze Current Repository'",
          vscode.TreeItemCollapsibleState.None
        ),
      ];
    }

    if (!element) {
      // Top-level sections
      const items = [
        new vscode.TreeItem("🗺️ Architecture Map", vscode.TreeItemCollapsibleState.None),
        new vscode.TreeItem("📜 Decision History", vscode.TreeItemCollapsibleState.None),
      ];
      items[0].command = { command: "onboardingCrew.openGuide", title: "Open Guide" };
      items[1].command = { command: "onboardingCrew.openGuide", title: "Open Guide" };

      (currentGuide.plan?.days || []).forEach((d) => {
        const dayItem = new vscode.TreeItem(
          `Day ${d.day}: ${d.title}`,
          vscode.TreeItemCollapsibleState.Collapsed
        );
        dayItem.contextValue = "day";
        dayItem.dayData = d;
        items.push(dayItem);
      });

      return items;
    }

    // Children of Day items
    if (element.dayData) {
      const children = [];
      const focusItem = new vscode.TreeItem(`🎯 Focus: ${element.dayData.focus}`);
      children.push(focusItem);

      if (element.dayData.files && element.dayData.files.length > 0) {
        element.dayData.files.forEach((f) => {
          const fileItem = new vscode.TreeItem(`📄 ${f}`);
          fileItem.command = {
            command: "vscode.open",
            title: "Open File",
            arguments: [
              vscode.Uri.joinPath(vscode.workspace.workspaceFolders[0].uri, f),
            ],
          };
          children.push(fileItem);
        });
      }

      const exerciseItem = new vscode.TreeItem(`🛠️ Exercise: ${element.dayData.exercise}`);
      children.push(exerciseItem);

      return children;
    }

    return [];
  }
}

function showGuideWebview(context, guide, jobId) {
  const panel = vscode.window.createWebviewPanel(
    "onboardingGuide",
    `Onboarding: ${guide.repo}`,
    vscode.ViewColumn.One,
    { enableScripts: true }
  );

  panel.webview.html = `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body { font-family: var(--vscode-font-family); color: var(--vscode-foreground); background: var(--vscode-editor-background); padding: 24px; line-height: 1.6; }
    h1 { color: var(--vscode-textLink-foreground); border-bottom: 1px solid var(--vscode-panel-border); padding-bottom: 8px; }
    h2 { color: var(--vscode-textLink-activeForeground); margin-top: 24px; }
    h3 { margin-top: 18px; color: var(--vscode-textPreformat-foreground); }
    .card { background: var(--vscode-editorWidget-background); border: 1px solid var(--vscode-panel-border); border-radius: 8px; padding: 16px; margin: 16px 0; }
    .chip { font-family: monospace; background: var(--vscode-badge-background); color: var(--vscode-badge-foreground); padding: 2px 6px; border-radius: 4px; font-size: 11px; margin-right: 4px; }
    pre { background: var(--vscode-textCodeBlock-background); padding: 12px; border-radius: 6px; overflow-x: auto; white-space: pre-wrap; font-size: 12px; }
    button { background: var(--vscode-button-background); color: var(--vscode-button-foreground); border: none; padding: 8px 16px; border-radius: 4px; cursor: pointer; }
    button:hover { background: var(--vscode-button-hoverBackground); }
  </style>
</head>
<body>
  <h1>📘 Onboarding Guide: ${guide.repo}</h1>
  <p><em>Level: ${guide.level} | Goal: ${guide.goal}</em></p>

  <div class="card">
    <h2>🗺️ Architecture Map</h2>
    <pre>${escapeHtml(guide.architecture_md)}</pre>
  </div>

  <div class="card">
    <h2>📜 Decision History & Why It Was Built</h2>
    <pre>${escapeHtml(guide.history_md)}</pre>
  </div>

  <h2>📅 7-Day Learning Path</h2>
  ${(guide.plan?.days || [])
    .map(
      (d) => `
    <div class="card">
      <h3>Day ${d.day}: ${escapeHtml(d.title)}</h3>
      <p><strong>Focus:</strong> ${escapeHtml(d.focus)}</p>
      <p><strong>Files:</strong> ${(d.files || [])
        .map((f) => `<span class="chip">${escapeHtml(f)}</span>`)
        .join(" ")}</p>
      <p><strong>Why It Matters:</strong> ${escapeHtml(d.why_it_matters)}</p>
      <p><strong>Exercise:</strong> ${escapeHtml(d.exercise)}</p>
    </div>`
    )
    .join("")}
</body>
</html>`;
}

function escapeHtml(text) {
  if (!text) return "";
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function activate(context) {
  const treeProvider = new OnboardingTreeProvider();
  vscode.window.registerTreeDataProvider("onboardingCrew.outline", treeProvider);

  context.subscriptions.push(
    vscode.commands.registerCommand("onboardingCrew.refresh", () => {
      treeProvider.refresh();
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("onboardingCrew.openGuide", () => {
      if (!currentGuide) {
        vscode.window.showInformationMessage("No active onboarding guide. Run 'Analyze Current Repository' first.");
        return;
      }
      showGuideWebview(context, currentGuide, currentJobId);
    })
  );

  context.subscriptions.push(
    vscode.commands.registerCommand("onboardingCrew.analyzeCurrentRepo", async () => {
      let defaultRepo = detectGitRemote();
      const repoUrl = await vscode.window.showInputBox({
        title: "Analyze GitHub Repository",
        prompt: "Enter the GitHub repository URL",
        value: defaultRepo || "https://github.com/",
      });

      if (!repoUrl) return;

      const level = await vscode.window.showQuickPick(
        ["beginner", "intermediate", "senior"],
        { placeHolder: "Select your experience level" }
      );
      if (!level) return;

      const goal = await vscode.window.showInputBox({
        title: "Your Goal",
        prompt: "What do you want to achieve?",
        value: "understand the codebase and make my first contribution",
      });

      const apiUrl = getApiUrl();
      const token = getGithubToken();

      vscode.window.withProgress(
        {
          location: vscode.ProgressLocation.Notification,
          title: `Onboarding Crew: Analyzing ${repoUrl}…`,
          cancellable: false,
        },
        async (progress) => {
          try {
            progress.report({ message: "Starting crew agents…" });
            const startRes = await makeRequest(`${apiUrl}/analyze`, "POST", {
              repo_url: repoUrl,
              level,
              goal: goal || "understand the codebase",
              github_token: token || undefined,
            });

            const jobId = startRes.job_id;
            currentJobId = jobId;

            // Poll status
            let done = false;
            while (!done) {
              await new Promise((r) => setTimeout(r, 2000));
              const statusData = await makeRequest(`${apiUrl}/status/${jobId}`);
              progress.report({
                message: `${statusData.message || "Working…"} (${statusData.progress || 0}%)`,
              });

              if (statusData.status === "done") {
                done = true;
              } else if (statusData.status === "error") {
                throw new Error(statusData.error || "Analysis failed.");
              }
            }

            // Load completed guide
            const guide = await makeRequest(`${apiUrl}/guide/${jobId}`);
            currentGuide = guide;
            treeProvider.refresh();

            vscode.window
              .showInformationMessage(
                `Onboarding guide ready for ${guide.repo}!`,
                "Open Guide"
              )
              .then((sel) => {
                if (sel === "Open Guide") {
                  showGuideWebview(context, guide, jobId);
                }
              });
          } catch (err) {
            vscode.window.showErrorMessage(`Onboarding failed: ${err.message}`);
          }
        }
      );
    })
  );
}

function deactivate() {}

module.exports = {
  activate,
  deactivate,
};
