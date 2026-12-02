"""HANA Report Studio engine.

Pipeline:  source (HANA / SQL DB / Excel / CSV)  ->  staged chunk files on disk
           ->  Excel workbook (detail sheets + 'Dashboard Data' + 'Report Info' + 'Refresh Log')
           ->  HTML dashboard (template + embedded aggregates + runtime that can reload the Excel)

Data never needs to pass through a chat window: everything streams in chunks on the
machine that runs the pipeline.
"""
__version__ = "1.0.0"

import os

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_DIR = os.path.join(ENGINE_DIR, "templates")
RUNTIME_DIR = os.path.join(ENGINE_DIR, "runtime")
PROJECT_FILES_DIR = os.path.join(ENGINE_DIR, "project_files")
