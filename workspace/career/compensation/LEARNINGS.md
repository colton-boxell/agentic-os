
## [Vera — 2026-08-01 | Source: code_audit.cass]
- career_market_search.sh embeds 200+ line prompt in bash heredoc making it unreadable and untestable
- No post-search URL verification step allows dead links in career market output

## [Vera — 2026-08-01 | Source: code_audit.cass]
- Embedded prompt includes URL integrity rules but lacks post-search verification step for returned URLs
- 200+ line prompt embedded in bash heredoc is unreadable and untestable
