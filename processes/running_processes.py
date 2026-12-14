"""List visible GUI and PowerShell processes with their Task Scheduler records."""

import ctypes
import json
import os
import subprocess
import sys
from ctypes import wintypes


PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TASK_SCHEDULER_QUERY = r"""
$processIds = @(ConvertFrom-Json ([Console]::In.ReadToEnd()))
$conditions = ($processIds | ForEach-Object { "Data[@Name='ProcessID']='$_'" }) -join ' or '
$xpath = "*[System[(EventID=129)] and EventData[$conditions]]"
$events = try {
	@(Get-WinEvent -LogName 'Microsoft-Windows-TaskScheduler/Operational' `
		-FilterXPath $xpath -ErrorAction Stop)
} catch {
	if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound,*') {
		@()
	} else {
		throw
	}
}
$events |
	ForEach-Object {
		$values = @{}
		foreach ($data in ([xml]$_.ToXml()).Event.EventData.Data) {
			$values[$data.Name] = $data.'#text'
		}
		[pscustomobject]@{
			ProcessID = [int]$values.ProcessID
			TaskName = $values.TaskName
			Path = $values.Path
		}
	} | ConvertTo-Json -Compress
"""

user32 = ctypes.WinDLL("user32", use_last_error=True) if sys.platform == "win32" else None
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True) if sys.platform == "win32" else None


def scheduled_tasks(process_ids: set[int]) -> dict[int, tuple[str, str]]:
	"""Return task names and executable paths recorded for process IDs."""
	if not process_ids:
		return {}

	result = subprocess.run(
		[
			"powershell.exe",
			"-NoProfile",
			"-NonInteractive",
			"-Command",
			TASK_SCHEDULER_QUERY,
		],
		input=json.dumps(sorted(process_ids)),
		capture_output=True,
		text=True,
		timeout=30,
	)
	if result.returncode:
		raise RuntimeError(result.stderr.strip() or "Task Scheduler query failed.")
	if not result.stdout.strip():
		return {}

	events = json.loads(result.stdout)
	if isinstance(events, dict):
		events = [events]
	return {
		event["ProcessID"]: (event["TaskName"], event["Path"])
		for event in events
		if event["ProcessID"] in process_ids
	}


def running_powershell_ids() -> set[int]:
	"""Return running PowerShell process IDs, excluding this query process."""
	result = subprocess.run(
		[
			"powershell.exe",
			"-NoProfile",
			"-NonInteractive",
			"-Command",
			"Get-Process -Name powershell,pwsh -ErrorAction SilentlyContinue "
			"| Where-Object Id -ne $PID | Select-Object -ExpandProperty Id "
			"| ConvertTo-Json -Compress",
		],
		capture_output=True,
		text=True,
		timeout=15,
	)
	if result.returncode:
		raise RuntimeError(result.stderr.strip() or "PowerShell process query failed.")
	if not result.stdout.strip():
		return set()
	process_ids = json.loads(result.stdout)
	if not isinstance(process_ids, list):
		process_ids = [process_ids]
	return {int(process_id) for process_id in process_ids}


def get_process_name(process_id: int) -> str:
	"""Return the executable name for a process ID."""
	process = kernel32.OpenProcess(
		PROCESS_QUERY_LIMITED_INFORMATION, False, process_id
	)
	if not process:
		return "<access denied>"

	try:
		buffer = ctypes.create_unicode_buffer(32768)
		size = wintypes.DWORD(len(buffer))
		if kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
			return os.path.basename(buffer.value)
		return "<unknown>"
	finally:
		kernel32.CloseHandle(process)


def gui_process_windows() -> dict[int, list[str]]:
	"""Collect titles of visible, titled top-level windows by process ID."""
	process_windows: dict[int, set[str]] = {}
	window_callback = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

	@window_callback
	def enum_window(window, _lparam):
		if user32.IsWindowVisible(window):
			title_length = user32.GetWindowTextLengthW(window)
			if not title_length:
				return True

			title = ctypes.create_unicode_buffer(title_length + 1)
			user32.GetWindowTextW(window, title, len(title))
			process_id = wintypes.DWORD()
			user32.GetWindowThreadProcessId(window, ctypes.byref(process_id))
			if process_id.value and title.value:
				process_windows.setdefault(process_id.value, set()).add(title.value)
		return True

	if not user32.EnumWindows(enum_window, 0):
		raise ctypes.WinError(ctypes.get_last_error())
	return {
		process_id: sorted(titles)
		for process_id, titles in process_windows.items()
	}


def main() -> None:
	if sys.platform != "win32":
		raise SystemExit("This script requires Windows.")
	sys.stdout.reconfigure(errors="backslashreplace")

	print(
		f"{'Process name':<40} {'Process ID':<10} "
		f"{'Window title':<50} Task Scheduler (Event 129)"
	)
	print(f"{'-' * 40} {'-' * 10} {'-' * 50} --------------------------")
	window_titles = gui_process_windows()
	process_ids = set(window_titles)
	try:
		process_ids.update(running_powershell_ids())
		tasks = scheduled_tasks(process_ids)
	except (OSError, subprocess.SubprocessError, RuntimeError, json.JSONDecodeError) as error:
		print(f"Warning: Could not query Task Scheduler history: {error}", file=sys.stderr)
		tasks = {}

	processes = sorted(
		((get_process_name(pid), pid) for pid in process_ids),
		key=lambda item: (item[0].lower(), item[1]),
	)
	for name, process_id in processes:
		task = tasks.get(process_id)
		title = " | ".join(window_titles.get(process_id, [])) or "-"
		task_info = f"{task[0]} ({task[1]})" if task else "no matching event"
		print(f"{name:<40} {process_id:<10} {title:<50} {task_info}")


if __name__ == "__main__":
	main()
