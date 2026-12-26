// Settings, Advanced: which AI apps on this computer may use Deja Vu1, how far
// they may go, and what they did (backend/ai_bridge.py).
window.AiApps = (() => {
  const LEVELS = [
    ['off', 'Off', 'No other AI app gets an answer.'],
    [
      'look',
      'Only look',
      'It can read the printer, your files, the queue, the camera and past prints. It changes nothing.'
    ],
    [
      'help',
      'Look and help',
      'It can also pause, set a light or a fan, line up files and save the rest of a stopped print.'
    ]
  ];
  let data = null;

  const ago = at => {
    const m = Math.max(0, Math.round((Date.now() / 1000 - at) / 60));
    return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : `${Math.round(m / 60)} h ago`;
  };

  function draw() {
    const host = $('ai-apps-body');
    if (!host || !data) return;
    const setup =
      data.level === 'off'
        ? ''
        : !data.config
          ? '<p class="ai-apps-note">Open this page on the computer running Deja Vu1 to see how to connect an app.</p>'
          : `<ol class="ai-apps-steps"><li>In Claude Desktop open Settings, Developer, <b>Edit Config</b>. Other apps have a list of MCP servers.</li>
          <li>Paste this into the file it shows. If the file already lists other servers, add only the <code>deja-vu1</code> part to them.</li>
          <li>Quit the app and open it again. Ask it &ldquo;How is my printer doing?&rdquo;</li></ol>
        <pre class="ai-apps-config" tabindex="0" aria-label="Settings to paste">${esc(data.config)}</pre>
        <p><button type="button" class="btn small" data-ai-apps="copy">Copy</button></p>`;
    const calls = data.calls.length
      ? `<h3 class="ai-apps-h">What it asked lately</h3><ul class="ai-apps-calls">${data.calls
          .slice(0, 6)
          .map(
            c =>
              `<li><code>${esc(c.tool)}</code> <span>${c.ok ? 'answered' : 'refused'}</span> <span class="muted">${esc(ago(c.at))}</span></li>`
          )
          .join('')}</ul>`
      : '';

    paint(
      host,
      `<fieldset class="ai-apps-levels"><legend class="sr-only">What another AI app may do</legend>${LEVELS.map(
        ([id, name, words]) =>
          `<label class="ai-apps-level"><input type="radio" name="ai-apps-level" value="${id}"${data.level === id ? ' checked' : ''}><span><b>${name}</b><small>${words}</small></span></label>`
      ).join('')}</fieldset>
      <p class="ai-apps-note">Heating, cancelling and starting a print always stay here, with a person. What an app reads, camera pictures included, goes to the company behind that app.</p>
      ${setup}${calls}`
    );
  }

  const onlineDemo = () => typeof tour !== 'undefined' && tour.on;

  async function load() {
    if (onlineDemo()) {
      data = { level: 'off', config: '', calls: [] };
      return draw();
    }
    const got = await getJSON('/api/ai-bridge').catch(() => null);
    if (got && got.calls) {
      data = got;
      draw();
    }
  }

  async function choose(level) {
    if (onlineDemo()) {
      toast('The online demo has no computer to connect. The installed app does this.', 'info');
      return draw();
    }
    const r = await postJSON('/api/ai-bridge/level', { level });
    if (r.ok) data = r.body;
    else {
      toast((r.body && r.body.error) || 'That could not be saved', 'bad');
      undoChange(document.querySelector('[name=ai-apps-level]'));
    }
    draw();
    const now = document.querySelector('#ai-apps-body input:checked');
    if (now) now.focus();
  }

  async function copy() {
    if (await copyText(data.config)) toast('Copied', 'ok');
    else {
      const range = document.createRange();
      range.selectNodeContents(document.querySelector('.ai-apps-config'));
      getSelection().removeAllRanges();
      getSelection().addRange(range);
      toast('Selected. Press Ctrl+C or ⌘C to copy', 'info');
    }
  }

  function init() {
    const host = $('ai-apps-body');
    if (!host) return;
    host.addEventListener('change', e => {
      if (e.target.name === 'ai-apps-level') choose(e.target.value);
    });
    host.addEventListener('click', e => {
      if (e.target.closest('[data-ai-apps="copy"]')) copy();
    });
    window.addEventListener('dv-section', e => {
      if (e.detail && e.detail.tab === 'modules') load();
    });
    load();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  return { load };
})();
