"""`python -m war1edit`, the `war1edit` command, and the entry script for the Windows package."""
from war1edit.app import main  # absolute: a packaged entry script has no parent package

if __name__ == "__main__":
    main()
