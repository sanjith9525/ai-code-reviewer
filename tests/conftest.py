"""Shared pytest fixtures."""
from __future__ import annotations

import pytest

# ---------------------------------------------------------------------------
# Sample diffs
# ---------------------------------------------------------------------------

SAMPLE_DIFF = """\
diff --git a/src/auth.py b/src/auth.py
index 1234567..abcdefg 100644
--- a/src/auth.py
+++ b/src/auth.py
@@ -10,7 +10,7 @@ def get_user(user_id):
     return db.query(User).filter(User.id == user_id).first()

-def authenticate(username, password):
+def authenticate(username: str, password: str) -> bool:
     user = db.query(User).filter(User.username == username).first()
     if not user:
         return False
@@ -20,5 +20,7 @@ def authenticate(username, password):
     return user.password == password


+def get_all_users():
+    query = f"SELECT * FROM users WHERE active = {True}"
+    return db.execute(query)
"""

SECURITY_DIFF = """\
diff --git a/src/api.py b/src/api.py
index 0000000..1111111 100644
--- a/src/api.py
+++ b/src/api.py
@@ -1,3 +1,15 @@
+import subprocess
+import os
+
+SECRET_KEY = "hardcoded-secret-key-12345"
+
+def run_command(user_input):
+    result = subprocess.run(user_input, shell=True, capture_output=True)
+    return result.stdout.decode()
+
+def get_user_data(user_id):
+    query = "SELECT * FROM users WHERE id = " + user_id
+    return db.execute(query)
+
 def hello():
     return "Hello, World!"
"""

MULTI_FILE_DIFF = """\
diff --git a/foo.py b/foo.py
index 0000000..1111111 100644
--- a/foo.py
+++ b/foo.py
@@ -1,3 +1,4 @@
 def hello():
-    return "hello"
+    return "Hello, World!"
+
diff --git a/bar.js b/bar.js
index 0000000..2222222 100644
--- a/bar.js
+++ b/bar.js
@@ -1,2 +1,3 @@
 function greet() {
+    console.log("hi");
 }
"""

NEW_FILE_DIFF = """\
diff --git a/new_module.py b/new_module.py
new file mode 100644
index 0000000..1234567
--- /dev/null
+++ b/new_module.py
@@ -0,0 +1,3 @@
+def new_function():
+    return True
+
"""


@pytest.fixture
def sample_diff() -> str:
    return SAMPLE_DIFF


@pytest.fixture
def security_diff() -> str:
    return SECURITY_DIFF


@pytest.fixture
def multi_file_diff() -> str:
    return MULTI_FILE_DIFF


@pytest.fixture
def new_file_diff() -> str:
    return NEW_FILE_DIFF
