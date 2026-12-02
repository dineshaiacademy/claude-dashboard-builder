HANA Report Studio - report project
====================================
report.yaml        what to extract (SQL), which template, how slots are bound, where outputs go
engine\            the reporting engine (self-contained copy; runs without Claude)
output\            the Excel workbook and HTML dashboard (share these)
data\staged\       streamed extracts (Parquet chunks) - safe to delete, rebuilt each refresh
logs\              refresh.log (detail), last_run.json (status), scheduler.log
templates\         put custom dashboard templates here

Daily use
  refresh.cmd                               run the full refresh now
  schedule_daily.ps1 -Time 06:30            run it automatically every day
  engine\hrs_cli.py status report.yaml      last run result

The dashboard shows the data embedded at the last refresh. Click "Load Excel" to load any newer
workbook, or keep both files together on SharePoint/an intranet site and it loads the workbook itself.
Close the workbook in Excel before the scheduled time (a locked file is saved as a dated copy instead).
