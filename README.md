# ankl
"Analyzer for K - large"

A reunion of static analyzers and other issue finders. Should return a large number of issues.

Command line parameter a directory or file. Including "." (i.e. the current directory).

# How to install
uv tool install git+<repo-url>

Then run the command printed by `ankl --setup`.

# How to develop
<pre>
cd .../ankl
uv run ankl --setup
# Do what it says.
</pre>
<pre>
kde-builder kcalc
</pre>

<pre>
cd .../ankl
uv run ankl ~/kde/src/kcalc
</pre>
