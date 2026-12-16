#!/usr/bin/env python3
"""CEO Dashboard MCP Server - Slash-style commands for a personal markdown dashboard"""

import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
import subprocess
import platform

from mcp.server.models import InitializationOptions
from mcp.server import NotificationOptions, Server
from mcp.server.stdio import stdio_server
import mcp.types as types

# Configuration: the dashboard is a git repo of markdown files.
# Set DASHBOARD_DIR to point at it; defaults to ~/dashboard.
CLAUDE_FILES_PATH = Path(os.environ.get("DASHBOARD_DIR", os.path.expanduser("~/dashboard")))

CEO_DASHBOARD_PATH = CLAUDE_FILES_PATH
TODO_FILE = CEO_DASHBOARD_PATH / "TODO.md"
FOCUS_FILE = CEO_DASHBOARD_PATH / ".current_focus"

server = Server("ceo-dashboard-mcp")

def read_file(filepath: Path) -> str:
    """Read a file and return its contents."""
    try:
        if filepath.exists():
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
        else:
            return f"File not found: {filepath}"
    except Exception as e:
        return f"Error reading file: {str(e)}"

def write_file(filepath: Path, content: str) -> bool:
    """Write content to a file."""
    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    except Exception as e:
        print(f"Error writing file: {str(e)}")
        return False

def run_git_command(command: str) -> str:
    """Run a git command in the dashboard directory."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd=str(CLAUDE_FILES_PATH),
            capture_output=True,
            text=True
        )
        return result.stdout or result.stderr or "Command executed successfully"
    except Exception as e:
        return f"Error running command: {str(e)}"

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """List all available CEO Dashboard commands."""
    return [
        types.Tool(
            name="help",
            description="Show all available CEO Dashboard commands with descriptions",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        ),
        types.Tool(
            name="status",
            description="Show current project status, active TODOs, and focus areas",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        ),
        types.Tool(
            name="todo",
            description="Display TODO list with optional filtering",
            inputSchema={
                "type": "object",
                "properties": {
                    "filter": {
                        "type": "string",
                        "description": "Filter TODOs: 'next', 'high', 'current', 'all'",
                        "default": "current"
                    }
                }
            }
        ),
        types.Tool(
            name="sync",
            description="Sync all changes to GitHub",
            inputSchema={
                "type": "object",
                "properties": {
                    "message": {
                        "type": "string",
                        "description": "Commit message",
                        "default": "CEO Dashboard sync"
                    }
                }
            }
        ),
        types.Tool(
            name="focus",
            description="Set or show current focus area",
            inputSchema={
                "type": "object",
                "properties": {
                    "area": {
                        "type": "string",
                        "description": "Focus area to set (leave empty to show current)"
                    }
                }
            }
        ),
        types.Tool(
            name="report",
            description="Generate a progress report",
            inputSchema={
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Report type: 'daily', 'weekly', 'courses'",
                        "default": "daily"
                    }
                }
            }
        ),
        types.Tool(
            name="optimize",
            description="Analyze and suggest optimizations for a project",
            inputSchema={
                "type": "object",
                "properties": {
                    "project": {
                        "type": "string",
                        "description": "Project to optimize: a folder inside the dashboard",
                        "default": "ceo-dashboard"
                    }
                }
            }
        ),
        types.Tool(
            name="quick",
            description="Quick lookups defined in quick.json (e.g. 'grades', 'deadlines', 'goals')",
            inputSchema={
                "type": "object",
                "properties": {
                    "action": {
                        "type": "string",
                        "description": "Quick action to perform"
                    }
                }
            }
        )
    ]

@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    """Handle tool execution."""
    
    if name == "help":
        help_text = """
# 🎯 CEO Dashboard Commands

## Core Commands
- `help` - Show this help message
- `status` - Current project status and active focus
- `todo [filter]` - Show TODOs (filters: next, high, current, all)
- `sync [message]` - Push changes to GitHub
- `focus [area]` - Set/show focus area

## Reporting Commands  
- `report [type]` - Generate reports (daily, weekly, courses)
- `quick [action]` - Quick lookups from quick.json
- `optimize [project]` - Analyze and optimize a project

## Workflow Commands
- `todo next` - Show only the next TODO item
- `todo high` - Show high priority items
- `sync "Quick update"` - Sync with custom message
- `report weekly` - Generate weekly progress report
- `quick grades` - Show current grade status
- `quick deadlines` - Show upcoming deadlines

## Usage Examples
1. Start your day: `status` → `todo next` → `focus "OS homework"`
2. End of day: `report daily` → `sync "EOD update"`
3. Weekly review: `report weekly` → `optimize <project>`

## Configuration
Repository Path: {}
Platform: {}
        """.format(CLAUDE_FILES_PATH, platform.system())
        return [types.TextContent(type="text", text=help_text)]
    
    elif name == "status":
        # Read current TODO file
        todo_content = read_file(TODO_FILE)
        
        # Read current focus
        current_focus = read_file(FOCUS_FILE).strip() if FOCUS_FILE.exists() else "Not set"
        
        # Count TODOs
        todo_stats = analyze_todos(todo_content)
        
        status_text = f"""
# 📊 CEO Dashboard Status
**Date**: {datetime.now().strftime('%Y-%m-%d %H:%M')}

## Current Focus
{current_focus}

## Goals
{read_file(CEO_DASHBOARD_PATH / "goals.md").strip()}

## Active TODOs
{extract_active_todos(todo_content, limit=3)}

## Quick Stats
- Total TODOs: {todo_stats['total']}
- Completed: {todo_stats['completed']}
- In Progress: {todo_stats['in_progress']}
- Not Started: {todo_stats['not_started']}
- Repository: {CLAUDE_FILES_PATH.name}

## Repository Status
Path exists: {CLAUDE_FILES_PATH.exists()}
TODO file exists: {TODO_FILE.exists()}
        """
        return [types.TextContent(type="text", text=status_text)]
    
    elif name == "todo":
        todo_filter = arguments.get("filter", "current") if arguments else "current"
        todo_content = read_file(TODO_FILE)
        
        if todo_filter == "next":
            todos = extract_next_todo(todo_content)
        elif todo_filter == "high":
            todos = extract_high_priority(todo_content)
        elif todo_filter == "all":
            todos = extract_all_todos(todo_content)
        else:
            todos = extract_active_todos(todo_content)
            
        return [types.TextContent(type="text", text=todos)]
    
    elif name == "sync":
        message = arguments.get("message", "CEO Dashboard sync") if arguments else "CEO Dashboard sync"
        
        # Git add, commit, push
        commands = [
            "git add -A",
            f'git commit -m "{message}"',
            "git push origin main"
        ]
        
        results = []
        for cmd in commands:
            result = run_git_command(cmd)
            results.append(f"{cmd}: {result}")
        
        return [types.TextContent(type="text", text="\n".join(results))]
    
    elif name == "focus":
        area = arguments.get("area") if arguments else None
        
        if area:
            # Save focus area to file
            if write_file(FOCUS_FILE, area):
                return [types.TextContent(type="text", text=f"✅ Focus set to: {area}")]
            else:
                return [types.TextContent(type="text", text="❌ Failed to save focus")]
        else:
            # Show current focus
            current_focus = read_file(FOCUS_FILE).strip() if FOCUS_FILE.exists() else "Not set"
            return [types.TextContent(type="text", text=f"Current focus: {current_focus}")]
    
    elif name == "report":
        report_type = arguments.get("type", "daily") if arguments else "daily"
        
        if report_type == "daily":
            report = generate_daily_report()
        elif report_type == "weekly":
            report = generate_weekly_report()
        else:
            report = generate_course_report()
            
        return [types.TextContent(type="text", text=report)]
    
    elif name == "optimize":
        project = arguments.get("project", "ceo-dashboard") if arguments else "ceo-dashboard"
        
        project_path = CLAUDE_FILES_PATH / project
        optimization = f"""
# 🔧 Optimization Analysis: {project}

## Current State
- Project path: {project_path}
- Exists: {project_path.exists()}
- Files: {count_files(project)}
- Last updated: {get_last_update(project)}

## Recommendations
1. Standardize file structure
2. Create missing documentation
3. Add automation scripts
4. Implement testing

## Next Actions
- [ ] Review current structure
- [ ] Create templates
- [ ] Set up automation
        """
        return [types.TextContent(type="text", text=optimization)]
    
    elif name == "quick":
        action = arguments.get("action", "help") if arguments else "help"
        
        quick_file = CEO_DASHBOARD_PATH / "quick.json"
        try:
            quick_actions = json.loads(read_file(quick_file)) if quick_file.exists() else {}
        except json.JSONDecodeError:
            quick_actions = {}

        result = quick_actions.get(action, "Available: " + (", ".join(quick_actions) or "none (add quick.json)"))
        return [types.TextContent(type="text", text=result)]
    
    else:
        return [types.TextContent(type="text", text=f"Unknown command: {name}")]

# Helper functions
def analyze_todos(content: str) -> dict:
    """Analyze TODO statistics from content."""
    stats = {
        'total': 0,
        'completed': 0,
        'in_progress': 0,
        'not_started': 0
    }
    
    lines = content.split('\n')
    for line in lines:
        if 'TODO-' in line:
            stats['total'] += 1
            if '✅' in line or 'COMPLETE' in line:
                stats['completed'] += 1
            elif 'In Progress' in line or '🔄' in line:
                stats['in_progress'] += 1
            elif '⬜' in line or 'Not Started' in line:
                stats['not_started'] += 1
    
    return stats

def extract_active_todos(content: str, limit: int = 5) -> str:
    """Extract active TODOs from the TODO.md content."""
    lines = content.split('\n')
    todos = []
    
    for line in lines:
        if 'TODO-' in line and ('⬜' in line or 'Not Started' in line):
            # Clean up the line for better display
            clean_line = line.replace('####', '').replace('⬜', '').strip()
            todos.append(f"- {clean_line}")
    
    if todos:
        return '\n'.join(todos[:limit])
    else:
        return "No active TODOs found"

def extract_next_todo(content: str) -> str:
    """Get the next TODO item."""
    lines = content.split('\n')
    
    for line in lines:
        if 'TODO-' in line and ('⬜' in line or 'Not Started' in line):
            clean_line = line.replace('####', '').replace('⬜', '').strip()
            return f"# Next TODO\n\n{clean_line}"
    
    return "No TODOs found"

def extract_high_priority(content: str) -> str:
    """Extract high priority items."""
    lines = content.split('\n')
    todos = []
    
    for line in lines:
        if ('high-priority' in line.lower() or 'URGENT' in line or '🔥' in line) and 'TODO' in line:
            clean_line = line.replace('####', '').replace('🔥', '').strip()
            todos.append(f"- {clean_line}")
    
    if todos:
        return "# High Priority Items\n\n" + '\n'.join(todos)
    else:
        return "No high priority items found"

def extract_all_todos(content: str) -> str:
    """Extract all TODOs."""
    lines = content.split('\n')
    todos = []
    
    for line in lines:
        if 'TODO-' in line:
            status = "✅" if ('✅' in line or 'COMPLETE' in line) else "⬜"
            clean_line = line.replace('####', '').replace('✅', '').replace('⬜', '').strip()
            todos.append(f"{status} {clean_line}")
    
    if todos:
        return "# All TODOs\n\n" + '\n'.join(todos)
    else:
        return "No TODOs found"

def generate_daily_report() -> str:
    """Generate a daily progress report."""
    todo_content = read_file(TODO_FILE)
    stats = analyze_todos(todo_content)
    
    return f"""
# Daily Report - {datetime.now().strftime('%Y-%m-%d')}

## TODO Progress
- Total: {stats['total']}
- Completed: {stats['completed']}
- In Progress: {stats['in_progress']}
- Not Started: {stats['not_started']}

## Today's Focus
{read_file(FOCUS_FILE).strip() if FOCUS_FILE.exists() else 'Not set'}

## Tomorrow's Priority
{extract_active_todos(todo_content, limit=3)}

## Blockers
- None identified
"""

def generate_weekly_report() -> str:
    """Generate weekly report."""
    todo_content = read_file(TODO_FILE)
    stats = analyze_todos(todo_content)
    
    return f"""
# Weekly Report - Week of {datetime.now().strftime('%Y-%m-%d')}

## Progress Summary
- TODOs completed: {stats['completed']}/{stats['total']}
- Completion rate: {(stats['completed']/stats['total']*100) if stats['total'] > 0 else 0:.1f}%

## Next Week Focus
{extract_high_priority(todo_content)}
"""

def generate_course_report() -> str:
    """Return the course tracker (courses.md in the dashboard)."""
    return read_file(CEO_DASHBOARD_PATH / "courses.md")

def count_files(project: str) -> int:
    """Count files in a project."""
    project_path = CLAUDE_FILES_PATH / project
    if project_path.exists():
        return len(list(project_path.rglob("*.*")))
    return 0

def get_last_update(project: str) -> str:
    """Get last update time for project."""
    project_path = CLAUDE_FILES_PATH / project
    if project_path.exists():
        # Get the most recent modification time
        try:
            mtime = max(f.stat().st_mtime for f in project_path.rglob("*") if f.is_file())
            return datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M')
        except:
            pass
    return "Unknown"

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="ceo-dashboard-mcp",
                server_version="1.1.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

if __name__ == "__main__":
    asyncio.run(main())

