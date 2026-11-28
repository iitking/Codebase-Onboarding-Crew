# Codebase Onboarding Crew — VS Code Extension

Point a crew of AI agents at your repository right from inside VS Code!

## Features

- **Automatic Git Remote Detection**: Automatically reads your current workspace's Git origin URL (`https://github.com/...`).
- **7-Day Learning Path Sidebar**: Inspect Day 1 to Day 7 onboarding cards in the dedicated VS Code activity bar.
- **Click-to-Open Code Files**: Clicking recommended files in the Day 1-7 view opens them instantly in your VS Code editor.
- **Interactive Guide Webview**: View architecture maps, Mermaid diagrams, and decision history side-by-side with your code.
- **Private Repository Support**: Configure your GitHub token under `onboardingCrew.githubToken`.

## Usage

1. Open any repository folder in VS Code.
2. Press `Cmd+Shift+P` (or `Ctrl+Shift+P` on Windows/Linux).
3. Type **Onboarding Crew: Analyze Current Repository**.
4. Select your experience level and goal.
5. Watch the notification progress bar as Cartographer, Historian, Tutor, and Quizzer build your personalized guide.
6. Click **Open Guide** to view the full interactive onboarding guide.

## Configuration

In your VS Code `settings.json`:

```json
{
  "onboardingCrew.apiUrl": "http://localhost:8000",
  "onboardingCrew.githubToken": "ghp_your_private_token"
}
```
