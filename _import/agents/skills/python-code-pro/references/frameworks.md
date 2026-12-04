# Framework conventions

Follow the repository’s existing use of its framework, including how it organizes modules, names components, and handles validation. Use the framework documentation and the Django examples below for decisions the repository leaves open.

## Django

- **Models:** PascalCase classes, snake_case fields and methods. The inner
  config class is always named `Meta`.
- **Views:** snake_case for function-based views, PascalCase for
  class-based views.
- **URLs:** snake_case pattern names (`name='article_list'`); the file is
  always `urls.py`.
- **Apps:** lowercase, preferably single words (`blog`, `payments`).
- **Templates:** lowercase with underscores or hyphens
  (`article_list.html`); template tags/filters are snake_case.
- **Forms and serializers:** PascalCase with a descriptive suffix
  (`ContactForm`, `ArticleSerializer`); managers/querysets likewise
  (`PublishedManager`, `ArticleQuerySet`).
- **Settings:** UPPER_SNAKE_CASE, same as constants (`ALLOWED_HOSTS`,
  `AUTH_USER_MODEL`); custom settings follow the same pattern.
