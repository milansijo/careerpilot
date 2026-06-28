# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Tools for the CareerPilot AI agents."""

import fitz  # PyMuPDF
import os
import tempfile

def parse_resume_pdf(file_path: str) -> dict:
    """Reads a PDF resume file and extracts its full text content.

    Use this tool to extract the text from a user's uploaded resume PDF
    so it can be analyzed for skills, education, experience, and projects.

    Args:
        file_path: The absolute file path to the PDF resume on disk.

    Returns:
        A dict with 'status' and 'text' keys. 'text' contains
        the full extracted text from the resume PDF.
    """
    try:
        # Security: Prevent arbitrary file reads / path injection
        abs_path = os.path.abspath(file_path)
        temp_dir = os.path.abspath(tempfile.gettempdir())
        
        if not abs_path.startswith(temp_dir):
            return {
                "status": "error", 
                "text": "Security Error: File access is restricted to the temporary directory."
            }
            
        if not os.path.exists(abs_path):
            return {"status": "error", "text": "File not found."}

        doc = fitz.open(abs_path)
        text_parts = []
        for page in doc:
            text_parts.append(page.get_text())
        doc.close()
        full_text = "\n".join(text_parts).strip()
        if not full_text:
            return {
                "status": "error",
                "text": "The PDF appears to be empty or contains only images/scans. No text could be extracted.",
            }
        return {"status": "success", "text": full_text}
    except Exception as e:
        return {"status": "error", "text": f"Failed to read PDF: {str(e)}"}
