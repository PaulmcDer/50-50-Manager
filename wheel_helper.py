import base64
import json
from pathlib import Path
import streamlit as st

WHEEL_HTML_TEMPLATE = """
<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; padding: 4px 8px; position: relative;">

    <canvas id="confettiCanvas" style="position: fixed; inset: 0; width: 100%; height: 100%; pointer-events: none; z-index: 50;"></canvas>

    <!-- Main Side-by-Side Flex Container -->
    <div style="display: flex; gap: 28px; justify-content: flex-start; align-items: flex-start; flex-wrap: wrap;">

        <!-- LEFT COLUMN: Live Entries List + Stacked Winners Card -->
        <div style="flex: 0 1 285px; max-width: 295px; display: flex; flex-direction: column; gap: 12px;">

            <!-- Entries Card -->
            <div style="background: #ffffff; border: 1.5px solid #e2ddd0; border-radius: 16px; box-shadow: 0 6px 18px rgba(17,17,17,0.10); overflow: hidden;">
                <div style="padding: 10px 14px; background: #111111; color: #ffffff; border-bottom: 3px solid #f4c414; display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-weight: 800; font-size: 14px;">🎟️ Entries (__COUNT__)</span>
                    <span id="shuffle-badge" style="font-size: 11px; background: rgba(244,196,20,0.22); color: #ffd53d; padding: 3px 8px; border-radius: 999px; font-weight: 700;">Ready</span>
                </div>
                <div style="padding: 7px 10px; background: #faf8f2; border-bottom: 1px solid #ebe6d8;">
                    <input id="entry-search" type="text" oninput="renderEntriesList()" placeholder="🔍 Search name..." style="width: 100%; box-sizing: border-box; padding: 6px 10px; border-radius: 8px; border: 1px solid #d6cfb8; font-size: 13px; outline: none;">
                </div>
                <div id="entries-list" style="height: 390px; overflow-y: auto; padding: 5px 10px; font-size: 13px; color: #1a1a1a;"></div>
            </div>

            <!-- Winners Display Card (Under Entries List) -->
            <div style="background: #ffffff; border: 1.5px solid #e2ddd0; border-radius: 16px; box-shadow: 0 6px 18px rgba(17,17,17,0.10); overflow: hidden;">
                <div style="padding: 9px 14px; background: #111111; color: #ffd53d; border-bottom: 3px solid #f4c414; display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-weight: 800; font-size: 13px; letter-spacing: 0.02em;">🏆 Draw Winners</span>
                    <button onclick="clearWinners()" title="Clear winners for a new draw" style="
                        padding: 3px 9px; font-size: 11px; font-weight: 700;
                        border-radius: 999px; border: 1px solid #f4c414;
                        background: rgba(244,196,20,0.16); color: #ffd53d; cursor: pointer;">
                        🗑️ Clear
                    </button>
                </div>

                <div style="padding: 10px 12px; display: flex; flex-direction: column; gap: 8px;">
                    <!-- 1. 50/50 Winner -->
                    <div style="padding: 8px 10px; border-radius: 10px; background: #f6f6f6; border-left: 4px solid #111111;">
                        <div style="font-size: 10px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.06em; color: #4a4a4a;">
                            1. 50/50 Winner
                        </div>
                        <div id="winner-5050-text" style="font-size: 14px; font-weight: 800; color: #111111; margin-top: 2px;">
                            — Waiting for spin —
                        </div>
                    </div>

                    <!-- 2. Auto-Renew Winner -->
                    <div style="padding: 8px 10px; border-radius: 10px; background: #fffbea; border-left: 4px solid #f4c414;">
                        <div style="font-size: 10px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.06em; color: #8a6900;">
                            2. Auto-Renew Winner
                        </div>
                        <div id="winner-autorenew-text" style="font-size: 14px; font-weight: 800; color: #111111; margin-top: 2px;">
                            — Waiting for spin —
                        </div>
                    </div>
                </div>
            </div>

        </div>

        <!-- RIGHT COLUMN: Wheel + Controls -->
        <div style="flex: 1 1 580px; max-width: 560px; text-align: center;">
            <div style="position: relative; width: 100%; max-width: 540px; margin: 0 auto 14px;">
                <div style="position: absolute; right: -8px; top: 50%; transform: translateY(-50%); width: 0; height: 0; border-top: 15px solid transparent; border-bottom: 15px solid transparent; border-right: 26px solid #d32f2f; z-index: 10; filter: drop-shadow(0 2px 4px rgba(0,0,0,0.45));"></div>

                <canvas id="wheelCanvas" width="580" height="580" style="width: 100%; height: auto; border-radius: 50%; box-shadow: 0 8px 26px rgba(17,17,17,0.28); border: 4px solid #111111; box-sizing: border-box; display: block;"></canvas>

                <div id="winner-banner" style="
                    display: none; position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
                    width: 88%; max-width: 380px; padding: 20px 16px; border-radius: 18px;
                    background: linear-gradient(135deg, rgba(17,17,17,0.97), rgba(38,38,38,0.97));
                    border: 3px solid #f4c414; color: #ffffff; z-index: 30;
                    box-shadow: 0 14px 36px rgba(0,0,0,0.55);">
                    <div id="winner-modal-label" style="font-size: 12px; letter-spacing: 0.14em; text-transform: uppercase; color: #ffd53d; font-weight: 800;">
                        🎉 Winning Ticket
                    </div>
                    <div id="winner-name" style="font-size: 26px; font-weight: 800; margin: 8px 0 14px; line-height: 1.2;"></div>
                    <button onclick="closeWinner()" style="
                        padding: 8px 20px; font-size: 13px; font-weight: 700;
                        border-radius: 999px; border: 1.5px solid #f4c414;
                        background: #f4c414; color: #111111; cursor: pointer;">
                        ✕ Close
                    </button>
                </div>
            </div>

                        <!-- Lock, Sound & Prize Pills -->
            <div style="display: flex; justify-content: center; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px;">
                <div style="display: inline-flex; align-items: center; gap: 8px; padding: 8px 14px; border-radius: 999px; background: #faf8f2; border: 1.5px solid #d6cfb8;">
                    <label style="display: inline-flex; align-items: center; gap: 8px; cursor: pointer; font-weight: 700; font-size: 13px; color: #111111; user-select: none;">
                        <input type="checkbox" id="unlock-toggle" onchange="toggleLock()" style="width: 17px; height: 17px; accent-color: #111111; cursor: pointer;">
                        <span id="lock-label">🔒 Wheel Locked</span>
                    </label>
                </div>

                <button id="sound-btn" onclick="toggleSound()" style="
                    padding: 8px 14px; font-size: 13px; font-weight: 700;
                    border-radius: 999px; border: 1.5px solid #d6cfb8;
                    background: #faf8f2; color: #111111; cursor: pointer;">
                    🔊 Sound On
                </button>

                <span id="prize-pill" style="
                    display: __PRIZE_DISPLAY__; padding: 8px 15px; font-size: 13px; font-weight: 800;
                    border-radius: 999px; background: #111111; color: #ffd53d;
                    border: 2px solid #f4c414; box-shadow: 0 3px 10px rgba(17,17,17,0.14);">
                    __PRIZE_LABEL__
                </span>
            </div>


            <!-- Shuffle & Spin Buttons -->
            <div style="display: flex; gap: 10px; justify-content: center; flex-wrap: wrap;">
                <button id="shuffle-btn" onclick="shuffleWheel()" disabled style="padding: 11px 18px; font-size: 15px; font-weight: 700; border-radius: 10px; border: 2px solid #b5b0a1; background: #f2f0ea; color: #8c8778; cursor: not-allowed;">
                    🔀 Shuffle
                </button>
                <button id="spin-btn" onclick="spinWheel()" disabled style="padding: 11px 26px; font-size: 16px; font-weight: 800; border-radius: 10px; border: none; background: #b5b0a1; color: #ffffff; cursor: not-allowed;">
                    🔒 Locked (__COUNT__ Entries)
                </button>
            </div>
        </div>

    </div>
</div>
<script>
let items = __ENTRIES_JSON__;
const totalCount = __COUNT__;
const logoSrc = __LOGO_JSON__;
const isAutoRenewMode = __IS_AUTO_RENEW__;
// Ballymore GFC Black & Yellow/Gold alternating slices
const colors = ["#111111", "#f4c414", "#262626", "#ffd53d"];
const canvas = document.getElementById("wheelCanvas");
const ctx = canvas.getContext("2d");
let currentAngle = 0;
let isSpinning = false;
let soundEnabled = true;
let audioCtx = null;
let lastTickSlice = -1;
let shuffleCount = 0;

function loadSavedWinners() {
    const w5050 = sessionStorage.getItem("ballymore_winner_5050") || "";
    const wAuto = sessionStorage.getItem("ballymore_winner_autorenew") || "";
    document.getElementById("winner-5050-text").innerText = w5050 || "— Waiting for spin —";
    document.getElementById("winner-autorenew-text").innerText = wAuto || "— Waiting for spin —";
}

function recordWinner(name) {
    const existing5050 = sessionStorage.getItem("ballymore_winner_5050") || "";
    if (isAutoRenewMode || existing5050) {
        sessionStorage.setItem("ballymore_winner_autorenew", name);
        document.getElementById("winner-modal-label").innerText = "🔄 Auto-Renew Winner";
    } else {
        sessionStorage.setItem("ballymore_winner_5050", name);
        document.getElementById("winner-modal-label").innerText = "🏆 50/50 Winner";
    }
    loadSavedWinners();
}

function clearWinners() {
    sessionStorage.removeItem("ballymore_winner_5050");
    sessionStorage.removeItem("ballymore_winner_autorenew");
    closeWinner();
    loadSavedWinners();
}

const logoImg = new Image();
let logoReady = false;
if (logoSrc) {
    logoImg.onload = () => {
        logoReady = true;
        drawWheel();
    };
    logoImg.src = logoSrc;
}

function renderEntriesList() {
    const container = document.getElementById("entries-list");
    const query = (document.getElementById("entry-search").value || "").toLowerCase().trim();
    const rows = [];

    for (let i = 0; i < items.length; i++) {
        if (query && !items[i].toLowerCase().includes(query)) continue;
        rows.push(
            '<div style="display:flex; gap:8px; padding:5px 6px; border-bottom:1px solid #f0ece1; align-items:center;">' +
            '<span style="min-width:28px; font-size:11px; font-weight:700; color:#7a6f52;">#' + (i + 1) + '</span>' +
            '<span style="font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">' + items[i] + '</span>' +
            '</div>'
        );
    }
    container.innerHTML = rows.length ? rows.join("") : '<div style="padding:16px; color:#7a6f52; text-align:center;">No matching entries</div>';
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

function playCheer() {
    if (!soundEnabled) return;
    ensureAudio();
    if (!audioCtx) return;

    const duration = 3.2;
    const sampleRate = audioCtx.sampleRate;
    const bufferSize = Math.floor(sampleRate * duration);
    const buffer = audioCtx.createBuffer(1, bufferSize, sampleRate);
    const data = buffer.getChannelData(0);

    // Pink-ish noise base for a warm, full crowd roar
    let b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0;
    for (let i = 0; i < bufferSize; i++) {
        const white = Math.random() * 2 - 1;
        b0 = 0.99886 * b0 + white * 0.0555179;
        b1 = 0.99332 * b1 + white * 0.0750759;
        b2 = 0.96900 * b2 + white * 0.1538520;
        b3 = 0.86650 * b3 + white * 0.3104856;
        b4 = 0.55000 * b4 + white * 0.5329522;
        b5 = -0.7616 * b5 - white * 0.0168980;
        data[i] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + white * 0.5362) * 0.12;
        b6 = white * 0.115926;
    }

    const noise = audioCtx.createBufferSource();
    noise.buffer = buffer;

    const now = audioCtx.currentTime;
    const masterGain = audioCtx.createGain();
    masterGain.gain.setValueAtTime(0.01, now);
    // Swell up like a crowd reacting to the winner
    masterGain.gain.linearRampToValueAtTime(0.65, now + 0.35);
    masterGain.gain.setValueAtTime(0.6, now + 1.8);
    masterGain.gain.exponentialRampToValueAtTime(0.001, now + duration);

    // Layer three vocal-formant bandpass filters to create the "YAAAAY!" crowd tone
    const formants = [
        { freq: 420, q: 2.2, gain: 0.9 },
        { freq: 880, q: 2.5, gain: 0.75 },
        { freq: 1750, q: 3.0, gain: 0.45 }
    ];

    formants.forEach(f => {
        const filter = audioCtx.createBiquadFilter();
        filter.type = "bandpass";
        // Slight upward pitch rise as the cheer swells
        filter.frequency.setValueAtTime(f.freq * 0.92, now);
        filter.frequency.linearRampToValueAtTime(f.freq * 1.08, now + 0.6);
        filter.Q.setValueAtTime(f.q, now);

        const fGain = audioCtx.createGain();
        fGain.gain.setValueAtTime(f.gain, now);

        noise.connect(filter);
        filter.connect(fGain);
        fGain.connect(masterGain);
    });

    masterGain.connect(audioCtx.destination);
    noise.start(now);
    noise.stop(now + duration);
}

function playWinSound() {
    if (!soundEnabled) return;
    ensureAudio();
    if (!audioCtx) return;

    // Celebratory chime notes
    const notes = [523.25, 659.25, 783.99, 1046.5];
    notes.forEach((freq, idx) => {
        const start = audioCtx.currentTime + idx * 0.09;
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, start);

        gain.gain.setValueAtTime(0.001, start);
        gain.gain.linearRampToValueAtTime(0.22, start + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.001, start + 0.8);

        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(start);
        osc.stop(start + 0.85);
    });

    // Trigger crowd cheer alongside the chime and confetti
    playCheer();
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
        lockLabel.style.color = "#8a6900";

        shuffleBtn.disabled = false;
        shuffleBtn.style.borderColor = "#111111";
        shuffleBtn.style.background = "#ffffff";
        shuffleBtn.style.color = "#111111";
        shuffleBtn.style.cursor = "pointer";

        spinBtn.disabled = false;
        spinBtn.style.background = "#f4c414";
        spinBtn.style.color = "#111111";
        spinBtn.style.border = "2px solid #111111";
        spinBtn.style.cursor = "pointer";
        spinBtn.style.boxShadow = "0 4px 12px rgba(17,17,17,0.22)";
        spinBtn.innerText = "🎡 Spin the Wheel (" + totalCount + " Entries)";
    } else {
        lockLabel.innerText = "🔒 Wheel Locked";
        lockLabel.style.color = "#111111";

        shuffleBtn.disabled = true;
        shuffleBtn.style.borderColor = "#b5b0a1";
        shuffleBtn.style.background = "#f2f0ea";
        shuffleBtn.style.color = "#8c8778";
        shuffleBtn.style.cursor = "not-allowed";

        spinBtn.disabled = true;
        spinBtn.style.background = "#b5b0a1";
        spinBtn.style.color = "#ffffff";
        spinBtn.style.border = "none";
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
    shuffleCount++;
    document.getElementById("shuffle-badge").innerText = "Shuffled ×" + shuffleCount;
    drawWheel();
    renderEntriesList();
}

function drawWheel() {
    const count = items.length;
    if (!count) return;
    const arc = (2 * Math.PI) / count;
    const cx = canvas.width / 2;
    const cy = canvas.height / 2;
    const radius = cx - 8;
    const hubRadius = 86;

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
            // Dark text on yellow slices (index 1 & 3), white text on black slices (index 0 & 2)
            ctx.fillStyle = (i % 2 === 1) ? "#111111" : "#ffffff";
            ctx.font = count > 120 ? "bold 10px sans-serif" : "bold 13px sans-serif";
            const label = items[i].length > 18 ? items[i].slice(0, 16) + "…" : items[i];
            ctx.fillText(label, radius - 16, 4);
            ctx.restore();
        }
    }

    ctx.beginPath();
    ctx.arc(cx, cy, hubRadius, 0, 2 * Math.PI);
    ctx.fillStyle = "#ffffff";
    ctx.fill();

    if (logoReady) {
        ctx.save();
        ctx.beginPath();
        ctx.arc(cx, cy, hubRadius - 4, 0, 2 * Math.PI);
        ctx.closePath();
        ctx.clip();

        const pad = 12;
        const boxSize = (hubRadius - pad) * 2;
        const scale = Math.min(boxSize / logoImg.width, boxSize / logoImg.height);
        const drawW = logoImg.width * scale;
        const drawH = logoImg.height * scale;
        ctx.drawImage(logoImg, cx - drawW / 2, cy - drawH / 2, drawW, drawH);
        ctx.restore();
    }

    ctx.beginPath();
    ctx.arc(cx, cy, hubRadius, 0, 2 * Math.PI);
    ctx.lineWidth = 5;
    ctx.strokeStyle = "#111111";
    ctx.stroke();
}

function launchConfetti() {
    const cCanvas = document.getElementById("confettiCanvas");
    const cCtx = cCanvas.getContext("2d");
    cCanvas.width = window.innerWidth;
    cCanvas.height = window.innerHeight;

    const palette = ["#111111", "#f4c414", "#ffd53d", "#ffffff", "#2e2e2e"];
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

    const cruiseDuration = 20000;
    const decelDuration = 12000;
    const totalDuration = cruiseDuration + decelDuration;

    const cruiseSpeed = (1.35 + cryptoRandom() * 0.25) * 2 * Math.PI;
    const cruiseAngle = cruiseSpeed * (cruiseDuration / 1000);
    const decelAngle = (cruiseSpeed * (decelDuration / 1000)) / 3 + cryptoRandom() * 2 * Math.PI;

    const startAngle = currentAngle;
    const startTime = performance.now();
    lastTickSlice = getSliceIndexAtPointer(currentAngle);

    function animate(now) {
        const elapsed = now - startTime;

        if (elapsed <= cruiseDuration) {
            currentAngle = startAngle + cruiseSpeed * (elapsed / 1000);
        } else {
            const decelElapsed = Math.min(elapsed - cruiseDuration, decelDuration);
            const t = decelElapsed / decelDuration;
            const easeOut = 1 - Math.pow(1 - t, 3);
            currentAngle = startAngle + cruiseAngle + decelAngle * easeOut;
        }

        drawWheel();

        const currentSlice = getSliceIndexAtPointer(currentAngle);
        if (currentSlice !== lastTickSlice) {
            lastTickSlice = currentSlice;
            playTick();
        }

        if (elapsed < totalDuration) {
            requestAnimationFrame(animate);
        } else {
            isSpinning = false;
            toggle.disabled = false;
            toggle.checked = false;
            toggleLock();

            const winningIndex = getSliceIndexAtPointer(currentAngle);
            const winnerName = items[winningIndex];
            document.getElementById("winner-name").innerText = winnerName;
            recordWinner(winnerName);
            document.getElementById("winner-banner").style.display = "block";
            playWinSound();
            launchConfetti();
        }
    }
    requestAnimationFrame(animate);
}

drawWheel();
renderEntriesList();
loadSavedWinners();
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
    entries: list[str],
    logo_filename: str = "ballymore_logo.png",
    is_auto_renew: bool = False,
    prize_label: str = "",
) -> None:
  html = (
      WHEEL_HTML_TEMPLATE.replace("__ENTRIES_JSON__", json.dumps(entries))
      .replace("__COUNT__", str(len(entries)))
      .replace("__LOGO_JSON__", json.dumps(_load_logo_data_uri(logo_filename)))
      .replace("__IS_AUTO_RENEW__", "true" if is_auto_renew else "false")
      .replace("__PRIZE_LABEL__", prize_label)
      .replace(
          "__PRIZE_DISPLAY__", "inline-block" if prize_label.strip() else "none"
      )
  )
  st.iframe(html, height=780)

