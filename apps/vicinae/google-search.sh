#!/bin/sh
# @vicinae.schemaVersion 1
# @vicinae.title Google
# @vicinae.mode silent
# @vicinae.packageName Web Search
# @vicinae.icon 🔍
# @vicinae.argument1 { "type": "text", "placeholder": "搜索内容", "percentEncoded": true }
# A script rather than a Vicinae shortcut: shortcuts put the query into the URL unencoded, so "c++" or "a&b" breaks.
exec /usr/bin/open "https://www.google.com/search?q=$1"
