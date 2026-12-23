---
inclusion: fileMatch
fileMatchPattern: ["**/*.md"]
---

# Markdown

## Document Structure

- Start with a single top-level heading (`#`) for the document title
- Use hierarchical heading levels (`##`, `###`, etc.) without skipping levels
- Keep heading hierarchy consistent throughout the document
- Use descriptive headings that clearly indicate section content
- Limit nesting depth to 3-4 levels for readability

## Headings

- Use sentence case for headings (capitalize first word only)
- Avoid trailing punctuation in headings
- Keep headings concise and descriptive
- Use headings to create a logical outline
- Ensure each heading adds value; avoid redundant headings

## Paragraphs and Line Breaks

- Keep paragraphs focused on a single idea
- Use blank lines between paragraphs for clarity
- Limit line length to 80-100 characters for readability
- Use hard line breaks sparingly; prefer paragraph breaks
- Avoid excessive blank lines (more than one between sections)

## Lists

- Use unordered lists (`-`, `*`, or `+`) for non-sequential items
- Use ordered lists (`1.`, `2.`, etc.) for sequential steps
- Maintain consistent list marker style within a document
- Indent nested lists with 2-4 spaces
- Use blank lines between list items only if items contain multiple paragraphs
- Keep list items concise; use sub-lists for complex information

## Code

- Use inline code (backticks) for commands, variables, and file names
- Use code blocks (triple backticks) for multi-line code examples
- Always specify the language for code blocks: ` ```javascript `
- Indent code blocks with 4 spaces if backticks unavailable
- Keep code examples short and focused
- Provide context before code examples
- Explain non-obvious code with comments

## Links and References

- Use descriptive link text; avoid "click here" or "link"
- Use relative paths for internal links: `[guide](./path/to/file.md)`
- Use absolute URLs for external links
- Place reference-style links at the end of sections or document
- Verify all links are valid and point to correct resources
- Use link titles for additional context when helpful

## Emphasis

- Use `**bold**` for important terms and UI elements
- Use `*italic*` for emphasis and variable names
- Avoid excessive emphasis; use sparingly for clarity
- Don't use emphasis for entire paragraphs
- Use bold for key concepts users should remember

## Tables

- Use tables for structured data comparisons
- Keep tables simple; avoid excessive columns
- Align content consistently (left, center, or right)
- Use header rows to clearly label columns
- Provide context before tables explaining their purpose
- Consider using lists instead of tables for simple data
- Do not wrap table cell content in bold (`**...**`), italics (`*...*` / `_..._`), or other emphasis markup. Terminal markdown renderers (render-markdown.nvim) count the emphasis characters when computing column width but conceal them on display, so emphasized cells push borders out of alignment. Keep table cells plain text.
- Inline code (`` `...` ``) in table cells is fine — it renders without breaking alignment.
- Emphasis and links are fine everywhere EXCEPT inside table cells.

## Blockquotes

- Use blockquotes for important notes, warnings, or quotes
- Use `>` for single-line blockquotes
- Use `>` for multi-line blockquotes
- Provide context for blockquotes
- Avoid excessive blockquotes; use sparingly

## Special Formatting

- Use `> **Note:**` for important information
- Use `> **Warning:**` for critical information
- Use `> **Tip:**` for helpful suggestions
- Use `> **Example:**` for illustrative content
- Maintain consistent formatting for special sections

## Images

- Use descriptive alt text for all images: `![alt text](image.url)`
- Keep image file sizes reasonable
- Use relative paths for local images
- Provide context before images
- Use images to clarify complex concepts
- Avoid images as the only explanation

## Formatting Best Practices

- Use consistent spacing and indentation
- Avoid multiple consecutive blank lines
- Use horizontal rules (`---`) sparingly to separate major sections
- Maintain consistent capitalization and punctuation
- Use consistent quote styles (straight quotes, not curly)

## Content Guidelines

- Write for your audience; avoid jargon or explain technical terms
- Use active voice: "The system processes requests" not "Requests are processed"
- Be concise; remove unnecessary words and repetition
- Use concrete examples over abstract explanations
- Provide step-by-step instructions for procedures
- Include expected outcomes for instructions

## Organization

- Group related information together
- Use a logical flow from simple to complex
- Provide a table of contents for long documents
- Use consistent section ordering across similar documents
- Include introduction and conclusion sections for longer documents

## Accessibility

- Use descriptive headings that work with screen readers
- Provide alt text for all images
- Use sufficient color contrast if including colored text
- Avoid using color alone to convey information
- Use semantic markdown (proper heading hierarchy)
- Keep line length reasonable for readability

## Maintenance

- Keep documentation in sync with code changes
- Review and update documentation regularly
- Fix broken links and outdated information
- Use version control for documentation
- Document the last update date for time-sensitive content
- Include contributor information when appropriate

## File Organization

- Use descriptive file names in lowercase with hyphens: `user-authentication.md`
- Group related documentation in directories
- Use `README.md` for directory overviews
- Keep file sizes manageable (under 2000 lines)
- Use consistent naming conventions across projects

## Front Matter

- Include YAML front matter for metadata when using static site generators
- Use `title` for document title
- Use `inclusion` and `fileMatchPattern` for conditional steering inclusion
- Keep front matter minimal and relevant
- Document front matter schema in project guidelines







