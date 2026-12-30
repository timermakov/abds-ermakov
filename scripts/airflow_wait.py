import os
import sys
import time
import urllib.request

from gen.config import load_env_file


def main() -> None:
    load_env_file()
    url = f"http://localhost:{os.environ.get('AIRFLOW_PORT', '8081')}/healthz"
    for _ in range(60):
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                if response.status == 200:
                    print("airflow is ready")
                    return
        except OSError:
            pass
        time.sleep(5)
    sys.exit("airflow did not become ready")


if __name__ == "__main__":
    main()
