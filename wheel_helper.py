import base64
import json
from pathlib import Path
import streamlit as st

WHEEL_HTML_TEMPLATE = """
<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; text-align: center; padding: 6px 10px; position: relative;">

    <!-- Confetti Canvas Overlay -->
    <canvas id="confettiCanvas" style="position: fixed; inset: 0; width: 100%; height: 100%; pointer-events: none; z-index: 50;"></canvas>

    <!-- Wheel Container (At Top so no scrolling needed) -->
    <div style="position: relative; width: 100%; max-width: 450px; margin: 0 auto 14px;">
        <!-- Red Pointer Arrow on Right -->
        <div style="position: absolute; right: -8px; top: 50%; transform: translateY(-50%); width: 0; height: 0; border-top: 15px solid transparent; border-bottom: 15px solid transparent; border-right: 26px solid #d32f2f; z-index: 10; filter: drop-shadow(0 2px 4px rgba(0,0,0,0.35));"></div>

        <canvas id="wheelCanvas" width="480" height="480" style="width: 100%; height: auto; border-radius: 50%; box-shadow: 0 8px 24px rgba(25,51,44,0.2); display: block;"></canvas>

        <!-- Winner Overlay Card (Appears cleanly over center without shifting layout) -->
        <div id="winner-banner" style="
            display: none; position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
            width: 88%; max-width: 380px; padding: 20px 16px; border-radius: 18px;
            background: linear-gradient(135deg, rgba(18,63,48,0.97), rgba(27,94,32,0.97));
            border: 3px solid #e7bd60; color: #ffffff; z-index: 30;
            box-shadow: 0 14px 36px rgba(0,0,0,0.45);">
            <div style="font-size: 12px; letter-spacing: 0.14em; text-transform: uppercase; color: #f2d995; font-weight: 800;">
                🎉 Winning Ticket
            </div>
            <div id="winner-name" style="font-size: 26px; font-weight: 800; margin: 8px 0 14px; line-height: 1.2;"></div>
            <button onclick="closeWinner()" style="
                padding: 8px 20px; font-size: 13px; font-weight: 700;
                border-radius: 999px; border: 1.5px solid #e7bd60;
                background: rgba(255,255,255,0.12); color: #ffffff; cursor: pointer;">
                ✕ Close
            </button>
        </div>
    </div>

    <!-- Controls Bar Directly Under Wheel -->
    <div style="display: flex; justify-content: center; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px;">
        <div style="display: inline-flex; align-items: center; gap: 8px; padding: 8px 14px; border-radius: 999px; background: #f4f7f5; border: 1.5px solid #cbd8d0;">
            <label style="display: inline-flex; align-items: center; gap: 8px; cursor: pointer; font-weight: 700; font-size: 13px; color: #19332c; user-select: none;">
                <input type="checkbox" id="unlock-toggle" onchange="toggleLock()" style="width: 17px; height: 17px; accent-color: #1b5e20; cursor: pointer;">
                <span id="lock-label">🔒 Wheel Locked</span>
            </label>
        </div>

        <button id="sound-btn" onclick="toggleSound()" style="
            padding: 8px 14px; font-size: 13px; font-weight: 700;
            border-radius: 999px; border: 1.5px solid #cbd8d0;
            background: #f4f7f5; color: #19332c; cursor: pointer;">
            🔊 Sound On
        </button>
    </div>

    <!-- Shuffle & Spin Buttons -->
    <div style="display: flex; gap: 10px; justify-content: center; flex-wrap: wrap;">
        <button id="shuffle-btn" onclick="shuffleWheel()" disabled style="padding: 11px 18px; font-size: 15px; font-weight: 700; border-radius: 10px; border: 2px solid #9eb0a6; background: #eef2f0; color: #7a8f84; cursor: not-allowed;">
            🔀 Shuffle
        </button>
        <button id="spin-btn" onclick="spinWheel()" disabled style="padding: 11px 26px; font-size: 16px; font-weight: 700; border-radius: 10px; border: none; background: #9eb0a6; color: #ffffff; cursor: not-allowed;">
            🔒 Locked (__COUNT__ Entries)
        </button>
    </div>
</div>

<script>
let items = __ENTRIES_JSON__;
const totalCount = __COUNT__;
const logoSrc = __LOGO_JSON__;
const colors = ["#1b5e20", "#2e7d32", "#e7bd60", "#123f30", "#388e3c", "#d4a037"];
const canvas = document.getElementById("wheelCanvas");
const ctx = canvas.getContext("2d");
let currentAngle = 0;
let isSpinning = false;
let soundEnabled = true;
let audioCtx = null;
let lastTickSlice = -1;

// Preload Ballymore GFC crest
const logoImg = new Image();
let logoReady = false;
if (logoSrc) {
    logoImg.onload = () => {
        logoReady = true;
        drawWheel();
    };
    logoImg.src = logoSrc;
}

function ensureAudio() {
    if (!audioCtx) {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (AudioContext) audioCtx = new AudioContext();
    }
    if (audioCtx && audioCtx.state === "suspended") {
        audioCtx.resume();
    }
}

function toggleSound() {
    soundEnabled = !soundEnabled;
    const btn = document.getElementById("sound-btn");
    btn.innerText = soundEnabled ? "🔊 Sound On" : "🔇 Muted";
    if (soundEnabled) {
        ensureAudio();
        playTick();
    }
}

// Crisp mechanical peg click as slices pass the pointer
function playTick() {
    if (!soundEnabled) return;
    ensureAudio();
    if (!audioCtx) return;

    const now = audioCtx.currentTime;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(680, now);
    osc.frequency.exponentialRampToValueAtTime(180, now + 0.035);

    gain.gain.setValueAtTime(0.18, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.035);

    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(now);
    osc.stop(now + 0.04);
}

// Celebratory major chord fanfare when winner is drawn
function playWinSound() {
    if (!soundEnabled) return;
    ensureAudio();
    if (!audioCtx) return;

    const notes = [523.25, 659.25, 783.99, 1046.50]; // C5, E5, G5, C6
    notes.forEach((freq, idx) => {
        const start = audioCtx.currentTime + idx * 0.09;
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, start);

        gain.gain.setValueAtTime(0.001, start);
        gain.gain.linearRampToValueAtTime(0.2, start + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.001, start + 0.75);

        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(start);
        osc.stop(start + 0.8);
    });
}

function closeWinner() {
    document.getElementById("winner-banner").style.display = "none";
}

function toggleLock() {
    const unlocked = document.getElementById("unlock-toggle").checked;
    const lockLabel = document.getElementById("lock-label");
    const shuffleBtn = document.getElementById("shuffle-btn");
    const spinBtn = document.getElementById("spin-btn");

    if (unlocked && !isSpinning) {
        ensureAudio();
        lockLabel.innerText = "🔓 Unlocked — Ready";
        lockLabel.style.color = "#1b5e20";

        shuffleBtn.disabled = false;
        shuffleBtn.style.borderColor = "#1b5e20";
        shuffleBtn.style.background = "#ffffff";
        shuffleBtn.style.color = "#1b5e20";
        shuffleBtn.style.cursor = "pointer";

        spinBtn.disabled = false;
        spinBtn.style.background = "#1b5e20";
        spinBtn.style.cursor = "pointer";
        spinBtn.style.boxShadow = "0 4px 12px rgba(27,94,32,0.25)";
        spinBtn.innerText = "🎡 Spin the Wheel (" + totalCount + " Entries)";
    } else {
        lockLabel.innerText = "🔒 Wheel Locked";
        lockLabel.style.color = "#19332c";

        shuffleBtn.disabled = true;
        shuffleBtn.style.borderColor = "#9eb0a6";
        shuffleBtn.style.background = "#eef2f0";
        shuffleBtn.style.color = "#7a8f84";
        shuffleBtn.style.cursor = "not-allowed";

        spinBtn.disabled = true;
        spinBtn.style.background = "#9eb0a6";
        spinBtn.style.cursor = "not-allowed";
        spinBtn.style.boxShadow = "none";
        spinBtn.innerText = isSpinning ? "🎡 Spinning..." : "🔒 Locked (" + totalCount + " Entries)";
    }
}

function cryptoRandom() {
    const arr = new Uint32Array(1);
    window.crypto.getRandomValues(arr);
    return arr[0] / (0xffffffff + 1);
}

function shuffleWheel() {
    if (isSpinning || !document.getElementById("unlock-toggle").checked) return;
    playTick();
    for (let i = items.length - 1; i > 0; i--) {
        const j = Math.floor(cryptoRandom() * (i + 1));
        [items[i], items[j]] = [items[j], items[i]];
    }
    drawWheel();
}

function drawWheel() {
    const count = items.length;
    if (!count) return;
    const arc = (2 * Math.PI) / count;
    const cx = canvas.width / 2;
    const cy = canvas.height / 2;
    const radius = cx - 8;
    const hubRadius = 74;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    for (let i = 0; i < count; i++) {
        const angle = currentAngle + i * arc;
        ctx.beginPath();
        ctx.fillStyle = colors[i % colors.length];
        ctx.moveTo(cx, cy);
        ctx.arc(cx, cy, radius, angle, angle + arc);
        ctx.lineTo(cx, cy);
        ctx.fill();

        if (count <= 120) {
            ctx.strokeStyle = "rgba(255,255,255,0.25)";
            ctx.lineWidth = 1;
            ctx.stroke();
        }

        if (count <= 260) {
            ctx.save();
            ctx.translate(cx, cy);
            ctx.rotate(angle + arc / 2);
            ctx.textAlign = "right";
            ctx.fillStyle = (i % colors.length === 2 || i % colors.length === 5) ? "#19332c" : "#ffffff";
            ctx.font = count > 120 ? "bold 9px sans-serif" : "bold 12px sans-serif";
            const label = items[i].length > 18 ? items[i].slice(0, 16) + "…" : items[i];
            ctx.fillText(label, radius - 14, 4);
            ctx.restore();
            }
            }
        
        // White center hub circle
        ctx.beginPath();
        ctx.arc(cx, cy, hubRadius, 0, 2 * Math.PI);
        ctx.fillStyle = "#ffffff";
        ctx.fill();
        
        // Ballymore GFC crest inside hub
        if (logoReady) {
            ctx.save();
            ctx.beginPath();
            ctx.arc(cx, cy, hubRadius - 4, 0, 2 * Math.PI);
            ctx.closePath();
            ctx.clip();
        
            const pad = 2;
            const boxSize = (hubRadius - pad) * 2;
            const scale = Math.min(boxSize / logoImg.width, boxSize / logoImg.height);
            const drawW = logoImg.width * scale;
            const drawH = logoImg.height * scale;
            ctx.drawImage(logoImg, cx - drawW / 2, cy - drawH / 2, drawW, drawH);
            ctx.restore();
        }
        
        // Gold outer ring around hub
        ctx.beginPath();
        ctx.arc(cx, cy, hubRadius, 0, 2 * Math.PI);
        ctx.lineWidth = 4;
        ctx.strokeStyle = "#e7bd60";
        ctx.stroke();
        }
        
        function launchConfetti() {
            const cCanvas = document.getElementById("confettiCanvas");
            const cCtx = cCanvas.getContext("2d");
            cCanvas.width = window.innerWidth;
            cCanvas.height = window.innerHeight;
        
            const palette = ["#1b5e20", "#e7bd60", "#ffffff", "#2e7d32", "#f2d995"];
            const pieces = Array.from({ length: 110 }, () => ({
                x: cCanvas.width / 2 + (Math.random() - 0.5) * 140,
                y: cCanvas.height / 2,
                vx: (Math.random() - 0.5) * 12,
                vy: -Math.random() * 11 - 4,
                size: Math.random() * 7 + 4,
                color: palette[Math.floor(Math.random() * palette.length)],
                rot: Math.random() * 360,
                vrot: (Math.random() - 0.5) * 12
            }));
        
            let frame = 0;
            function step() {
                cCtx.clearRect(0, 0, cCanvas.width, cCanvas.height);
                pieces.forEach(p => {
                    p.x += p.vx;
                    p.y += p.vy;
                    p.vy += 0.35;
                    p.rot += p.vrot;
                    cCtx.save();
                    cCtx.translate(p.x, p.y);
                    cCtx.rotate((p.rot * Math.PI) / 180);
                    cCtx.fillStyle = p.color;
                    cCtx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.6);
                    cCtx.restore();
                });
                frame++;
                if (frame < 130) {
                    requestAnimationFrame(step);
                } else {
                    cCtx.clearRect(0, 0, cCanvas.width, cCanvas.height);
                }
            }
            requestAnimationFrame(step);
        }
        
        function getSliceIndexAtPointer(angle) {
            const normalized = (2 * Math.PI - (angle % (2 * Math.PI))) % (2 * Math.PI);
            const arc = (2 * Math.PI) / items.length;
            return Math.floor(normalized / arc) % items.length;
        }
        
        function spinWheel() {
            const toggle = document.getElementById("unlock-toggle");
            if (isSpinning || !toggle.checked || items.length === 0) return;
        
            ensureAudio();
            isSpinning = true;
            toggle.disabled = true;
            toggleLock();
            closeWinner();
        
            const extraSpins = (8 + cryptoRandom() * 5) * 2 * Math.PI;
            const duration = 6800;
            const startAngle = currentAngle;
            const startTime = performance.now();
            lastTickSlice = getSliceIndexAtPointer(currentAngle);
        
            function animate(now) {
                const elapsed = now - startTime;
                const progress = Math.min(elapsed / duration, 1);
                const easeOut = 1 - Math.pow(1 - progress, 3);
                currentAngle = startAngle + extraSpins * easeOut;
                drawWheel();
        
                const currentSlice = getSliceIndexAtPointer(currentAngle);
                if (currentSlice !== lastTickSlice) {
                    lastTickSlice = currentSlice;
                    playTick();
                }
        
                if (progress < 1) {
                    requestAnimationFrame(animate);
                } else {
                    isSpinning = false;
                    toggle.disabled = false;
                    toggle.checked = false;
                    toggleLock();
        
                    const winningIndex = getSliceIndexAtPointer(currentAngle);
                    document.getElementById("winner-name").innerText = items[winningIndex];
                    document.getElementById("winner-banner").style.display = "block";
                    playWinSound();
                    launchConfetti();
                }
            }
            requestAnimationFrame(animate);
        }
        
        drawWheel();
        </script>
        """

def _load_logo_data_uri(logo_filename: str = "ballymore_logo.png") -> str:
  logo_path = Path(__file__).parent / logo_filename
  if not logo_path.exists():
    return ""
  mime = (
      "image/jpeg"
      if logo_path.suffix.lower() in {".jpg", ".jpeg"}
      else "image/png"
  )
  encoded = base64.b64encode(logo_path.read_bytes()).decode("ascii")
  return f"data:{mime};base64,{encoded}"


def render_spinning_wheel(
    entries: list[str], logo_filename: str = "ballymore_logo.png"
) -> None:
  html = (
      WHEEL_HTML_TEMPLATE.replace("__ENTRIES_JSON__", json.dumps(entries))
      .replace("__COUNT__", str(len(entries)))
      .replace("__LOGO_JSON__", json.dumps(_load_logo_data_uri(logo_filename)))
  )
  st.iframe(html, height=600)
