// Runs the real Python package in the browser, away from the page, so that nothing ever freezes.
const FILES = [
  "dryrun/__init__.py", "dryrun/draw.py", "dryrun/town.py", "dryrun/caller.py", "dryrun/world.py", "dryrun/judge.py",
  "dryrun/host.py", "dryrun/exam.py", "dryrun/attack.py", "agents/good.py", "agents/cheats.py", "agents/llm.py", "page/bridge.py",
];
const HOME = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";

const ready = (async () => {
  const { loadPyodide } = await import(HOME + "pyodide.mjs");
  const python = await loadPyodide({ indexURL: HOME });
  for (const file of FILES) {
    const text = await (await fetch("../" + file)).text();
    const at = "/dry-run/" + file;
    python.FS.mkdirTree(at.slice(0, at.lastIndexOf("/")));
    python.FS.writeFile(at, text);
  }
  python.runPython("import sys; sys.path.insert(0, '/dry-run/page'); import bridge");
  return python.pyimport("bridge");
})();

ready.then(() => postMessage({ ready: true }), (problem) => postMessage({ failed: String(problem) }));

onmessage = async ({ data: { id, call, args } }) => {
  try {
    const bridge = await ready;
    postMessage({ id, value: JSON.parse(bridge[call](...args)) });
  } catch (problem) {
    postMessage({ id, problem: String(problem) });
  }
};
