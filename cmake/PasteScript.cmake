# Pastes a script file into a page, in place of <script>/*MARKER*/</script>:
# the browser client's own scripts (browser/loader.js, browser/voice/) ship
# inside index.html, with no new file to download, publish or deploy.
#
# The output is rewritten only when its content changes (configure_file), so
# the client relinks only then.
function(mythos_paste_script page_in marker script page_out)
  file(READ "${page_in}" _page)
  file(READ "${script}" _code)
  set(_tag "<script>/*${marker}*/</script>")
  string(FIND "${_page}" "${_tag}" _at)
  if(_at EQUAL -1)
    message(FATAL_ERROR "${page_in} has no ${_tag} marker for ${script}")
  endif()
  # emscripten replaces {{{ SCRIPT }}} in the shell and preprocesses it
  string(FIND "${_code}" "{{{" _braces)
  if(NOT _braces EQUAL -1)
    message(FATAL_ERROR "${script} must not contain three braces in a row (the emscripten shell marker)")
  endif()
  string(FIND "${_code}" "</script" _end)
  if(NOT _end EQUAL -1)
    message(FATAL_ERROR "${script} must not contain the end of a script tag")
  endif()
  string(REPLACE "${_tag}" "<script>\n${_code}</script>" _page "${_page}")
  file(WRITE "${page_out}.tmp" "${_page}")
  configure_file("${page_out}.tmp" "${page_out}" COPYONLY)
endfunction()
