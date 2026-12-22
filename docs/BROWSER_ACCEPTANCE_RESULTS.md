# Chrome acceptance

PASS - AUTOMATED TEST VERIFIED for saved article recovery. Initial live submission failed during editing. Retry used the same account and job through the API. A final browser pass signed in and reopened the completed job without new generation. The first pass used local port routing. The final pass connected directly to 8037. No captured console errors, page errors or HTTP 5xx responses in the final pass.

- register_and_login / True
- route_/ / True
- route_/generator / True
- route_/monitor / True
- route_/research / True
- route_/articles / True
- route_/images / True
- route_/quality / True
- route_/cloud / True
- route_/benchmarks / True
- route_/history / True
- route_/settings / True
- cloud_monitor_real_metrics / True
- generation / True
- library / True
- library_search / True
- editor_save_and_refresh_persistence / True
- all_5_exports_downloaded / True
- mobile_viewport_layout / True
- sign_out / True
- login_again / True

|Download|Bytes|Validated|
|---|---:|---|
|markdown|10366|True|
|html|11491|True|
|pdf|11532|True|
|docx|5559|True|
|zip|4574|True|

Markdown was compared with the saved version. HTML, DOCX and ZIP were checked for the edit marker. PDF checks covered header, page structure and EOF only. Screenshots are in acceptance-generator.png and acceptance-editor.png.
