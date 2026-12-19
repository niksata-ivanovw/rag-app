"""
One account per dataset: the app searches all of an account's documents, so two datasets in one
account would change each other's retrieval results.
"""
# dataset -> (account email, suffix of its variables in evaluation/.env)
ACCOUNTS = {
    "mini_wikipedia": ("eval-bench@example.com", ""),
    "bg": ("eval-bench-bg@example.com", "_BG"),
    "bg_wiki": ("eval-bench-bg-wiki@example.com", "_BG_WIKI"),
}
