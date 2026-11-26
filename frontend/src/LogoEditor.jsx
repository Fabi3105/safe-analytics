import React, { useCallback, useEffect, useRef, useState } from "react";

// Mesma proporcao da area do logo no painel (180 x 80) e no relatorio (ate 4,6 x 2,2 cm).
export const FRAME_W = 270;
export const FRAME_H = 120;
const EXPORT_SCALE = 3;

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Não foi possível abrir a imagem."));
    image.src = src;
  });
}

// Area com conteudo: ignora pixels transparentes e quase brancos das bordas.
function contentBox(image) {
  const canvas = document.createElement("canvas");
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(image, 0, 0);
  const { data, width, height } = ctx.getImageData(0, 0, canvas.width, canvas.height);
  let top = height, left = width, right = -1, bottom = -1;
  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const i = (y * width + x) * 4;
      const empty = data[i + 3] < 16 || (data[i] > 245 && data[i + 1] > 245 && data[i + 2] > 245);
      if (!empty) {
        if (x < left) left = x;
        if (x > right) right = x;
        if (y < top) top = y;
        if (y > bottom) bottom = y;
      }
    }
  }
  if (right < 0) return { sx: 0, sy: 0, sw: width, sh: height };
  const pad = Math.round(Math.max(right - left, bottom - top) * 0.04);
  const sx = Math.max(0, left - pad), sy = Math.max(0, top - pad);
  return { sx, sy, sw: Math.min(width, right + pad + 1) - sx, sh: Math.min(height, bottom + pad + 1) - sy };
}

function draw(ctx, image, box, view, width, height, white) {
  ctx.clearRect(0, 0, width, height);
  if (white) {
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, width, height);
  }
  const fit = Math.min(width / box.sw, height / box.sh) * view.zoom;
  const w = box.sw * fit, h = box.sh * fit;
  const unit = width / FRAME_W;
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(image, box.sx, box.sy, box.sw, box.sh, (width - w) / 2 + view.x * unit, (height - h) / 2 + view.y * unit, w, h);
}

export default function LogoEditor({ source, onApply, onCancel }) {
  const canvas = useRef(null);
  const drag = useRef(null);
  const [image, setImage] = useState(null);
  const [full, setFull] = useState(null);
  const [trimmed, setTrimmed] = useState(null);
  const [trim, setTrim] = useState(true);
  const [white, setWhite] = useState(false);
  const [view, setView] = useState({ zoom: 1, x: 0, y: 0 });
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    loadImage(source).then((loaded) => {
      if (!alive) return;
      setImage(loaded);
      setFull({ sx: 0, sy: 0, sw: loaded.naturalWidth, sh: loaded.naturalHeight });
      setTrimmed(contentBox(loaded));
    }).catch((failure) => setError(failure.message));
    return () => { alive = false; };
  }, [source]);

  const box = trim ? trimmed : full;
  useEffect(() => {
    if (!image || !box || !canvas.current) return;
    const ratio = window.devicePixelRatio || 1;
    const element = canvas.current;
    element.width = FRAME_W * ratio;
    element.height = FRAME_H * ratio;
    draw(element.getContext("2d"), image, box, view, element.width, element.height, white);
  }, [image, box, view, white]);

  const reset = () => setView({ zoom: 1, x: 0, y: 0 });
  const onPointerDown = (event) => {
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { x: event.clientX, y: event.clientY, start: view };
  };
  const onPointerMove = (event) => {
    if (!drag.current) return;
    const { x, y, start } = drag.current;
    setView({ ...start, x: start.x + event.clientX - x, y: start.y + event.clientY - y });
  };
  const onPointerUp = () => { drag.current = null; };
  const onWheel = (event) => {
    event.preventDefault();
    setView((old) => ({ ...old, zoom: Math.min(4, Math.max(0.3, old.zoom * (event.deltaY < 0 ? 1.08 : 0.93))) }));
  };
  const nudge = useCallback((dx, dy) => setView((old) => ({ ...old, x: old.x + dx, y: old.y + dy })), []);

  const apply = () => {
    const out = document.createElement("canvas");
    out.width = FRAME_W * EXPORT_SCALE;
    out.height = FRAME_H * EXPORT_SCALE;
    draw(out.getContext("2d"), image, box, view, out.width, out.height, white);
    onApply(out.toDataURL("image/png").split(",", 2)[1]);
  };

  return (
    <div className="logo-editor stack" role="dialog" aria-label="Ajustar logo">
      <div>
        <b>Ajuste o logo à área do painel e do relatório</b>
        <p className="muted small">Arraste a imagem para posicionar e use o zoom ou a roda do mouse. O retângulo mostra exatamente a área que aparece no painel e no relatório.</p>
      </div>
      {error && <p className="notice critical">{error}</p>}
      <div className="logo-frame">
        <canvas ref={canvas} style={{ width: FRAME_W, height: FRAME_H }} onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp} onPointerCancel={onPointerUp} onWheel={onWheel}
          tabIndex={0} aria-label="Prévia do logo. Use as setas para mover."
          onKeyDown={(event) => { const step = event.shiftKey ? 10 : 2; const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }; if (moves[event.key]) { event.preventDefault(); nudge(...moves[event.key]); } }} />
      </div>
      <label className="logo-zoom">Zoom
        <input type="range" min="0.3" max="4" step="0.01" value={view.zoom} onChange={(event) => setView((old) => ({ ...old, zoom: Number(event.target.value) }))} />
        <span>{Math.round(view.zoom * 100)}%</span>
      </label>
      <div className="actions start">
        <label className="check"><input type="checkbox" checked={trim} onChange={(event) => { setTrim(event.target.checked); reset(); }} />Cortar bordas vazias</label>
        <label className="check"><input type="checkbox" checked={white} onChange={(event) => setWhite(event.target.checked)} />Fundo branco</label>
        <button type="button" onClick={reset}>Centralizar</button>
      </div>
      <div className="actions">
        <button type="button" onClick={onCancel}>Cancelar</button>
        <button type="button" className="primary" disabled={!image} onClick={apply}>Usar este enquadramento</button>
      </div>
    </div>
  );
}
