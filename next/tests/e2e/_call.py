"""ONE CALL INTO THE PAGE THAT RETURNS A PROMISE — started, waited for ON THE PAGE, then read (TF-15, RULED 2026-11-29).

Why not `page.evaluate("async …")`: with it the browser's inspector holds the promise it is awaiting WEAKLY. In the one
microtask between that promise's fulfilment and the inspector's own reaction to it, nothing else refers to the promise;
a garbage collection that falls there collects it and the browser answers the call with «Promise was collected» — which
the driver reports as «Execution context was destroyed, most likely because of a navigation». The page did not navigate
and the app's work completed (measured; reproduced on a bare page over raw CDP, Chromium 145.0.7632.6). On the
certificate a store change is followed, in that same turn, by a text fit that makes garbage — which is where two gates
lost `photos_manage.py`.

So nothing of the driver's is left pending on the page across the call:
  1. START  — a synchronous evaluation starts the call and returns the key its outcome will be kept under;
  2. WAIT   — for the page itself to say the call has settled (`window[key]` is set). The driver's own wait re-asks the
              page if its question is lost; the call is never made twice;
  3. READ   — a synchronous evaluation reads the outcome and clears it.
A rejection is raised here with the page's message, as page.evaluate raised it. No sleep, no retry of the call.
"""


class CallRejected(Exception):
    """The page's promise rejected; the message is the page's own."""


def call(pg, expression, arg=None, timeout=0):
    """`expression` is a function expression — `async (a) => …` — exactly as it would be given to page.evaluate.
    `timeout` (ms) is for the wait; 0, as page.evaluate, waits as long as the call takes."""
    key = pg.evaluate(
        "(a) => { const k = '__zcall' + Math.random().toString(36).slice(2); window[k] = null;"
        " Promise.resolve(a).then(%s).then((v) => { window[k] = { v }; }, (e) => { window[k] = { e: String((e && (e.stack || e.message)) || e) }; });"
        " return k; }" % expression, arg)
    pg.wait_for_function("(k) => window[k] !== null", arg=key, timeout=timeout)
    out = pg.evaluate("(k) => { const r = window[k]; delete window[k]; return r; }", key)
    if 'e' in out: raise CallRejected(out['e'])
    return out.get('v')
