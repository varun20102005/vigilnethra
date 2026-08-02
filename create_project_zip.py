"""
Creates clean ZIP archive of the modified VigilNetra project.
"""
import os
import zipfile

def create_project_zip():
    output_filename = "vigilnetra_modified_project.zip"
    print("Creating ZIP archive of modified project...")

    exclude_dirs = {".venv", ".pytest_cache", "__pycache__", ".git", "logs"}
    exclude_exts = {".zip", ".pyc", ".avi"}

    root_dir = "."

    with zipfile.ZipFile(output_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in exclude_dirs and not d.startswith("__pycache__")]
            for file in files:
                if any(file.endswith(ext) for ext in exclude_exts):
                    continue
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, root_dir)
                try:
                    zipf.write(file_path, arcname)
                except FileNotFoundError:
                    pass

    print(f"Project ZIP created successfully: {output_filename} ({os.path.getsize(output_filename)} bytes)")

if __name__ == "__main__":
    create_project_zip()
