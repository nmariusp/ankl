# ankl
"Analyzer for K - large"

A reunion of static analyzers and other issue finders. Should return a large number of issues.

Command line parameter is a directory or file. E.g. "." is the current directory.

# How to use if you do not want to write to this git repo
<pre>
uv tool install git+https://github.com/nmariusp/ankl.git
</pre>

<pre>
ankl --setup
# At the end of the output there will be a command line.
# Package manager to install binary packages.
# Run that command.
ankl {directory}
# Or
ankl {file}
</pre>

# How to develop
<pre>
cd .
uv run ankl --setup
# Do what it says.
</pre>

<pre>
kde-builder kcalc
</pre>

<pre>
cd .
uv run ankl ~/kde/src/kcalc
</pre>
