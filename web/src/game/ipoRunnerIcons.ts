/** Draw scalable procedural Canvas 2D icons for the game's learning entities. */
/** Render one entity glyph centered at the supplied canvas coordinates. */
export function drawEntityIcon(
  ctx: CanvasRenderingContext2D,
  id: string,
  cx: number,
  cy: number,
  size: number,
  strokeColor: string
): void {
  // Why: Translate to the entity center once so each glyph shares the same normalized coordinate system.
  const s = size * 0.42;
  ctx.save();
  ctx.translate(cx, cy);
  ctx.strokeStyle = strokeColor;
  ctx.fillStyle = strokeColor;
  ctx.lineWidth = Math.max(1.3, s * 0.19);
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';

  switch (id) {
    case 'strong_qib':
    case 'dii_support':
      // Institution pillar
      ctx.beginPath();
      ctx.moveTo(-s, -s * 0.35);
      ctx.lineTo(0, -s * 0.95);
      ctx.lineTo(s, -s * 0.35);
      ctx.closePath();
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(-s * 0.65, -s * 0.3);
      ctx.lineTo(-s * 0.65, s * 0.65);
      ctx.moveTo(0, -s * 0.3);
      ctx.lineTo(0, s * 0.65);
      ctx.moveTo(s * 0.65, -s * 0.3);
      ctx.lineTo(s * 0.65, s * 0.65);
      ctx.moveTo(-s * 0.95, s * 0.72);
      ctx.lineTo(s * 0.95, s * 0.72);
      ctx.stroke();
      break;

    case 'anchor_lockin':
      // Lock badge
      ctx.strokeRect(-s * 0.65, -s * 0.05, s * 1.3, s * 0.95);
      ctx.beginPath();
      ctx.arc(0, -s * 0.1, s * 0.42, Math.PI, 0);
      ctx.stroke();
      break;

    case 'fresh_capex':
    case 'growing_margins':
    case 'sector_tailwind':
      // Rising growth arrow
      ctx.beginPath();
      ctx.moveTo(-s * 0.85, s * 0.6);
      ctx.lineTo(-s * 0.2, s * 0.05);
      ctx.lineTo(s * 0.2, s * 0.32);
      ctx.lineTo(s * 0.8, -s * 0.62);
      ctx.moveTo(s * 0.32, -s * 0.62);
      ctx.lineTo(s * 0.8, -s * 0.62);
      ctx.lineTo(s * 0.8, -s * 0.12);
      ctx.stroke();
      break;

    case 'fair_pe':
      // Balance scale
      ctx.beginPath();
      ctx.moveTo(0, -s * 0.8);
      ctx.lineTo(0, s * 0.75);
      ctx.moveTo(-s * 0.85, -s * 0.4);
      ctx.lineTo(s * 0.85, -s * 0.4);
      ctx.moveTo(-s * 0.85, -s * 0.4);
      ctx.lineTo(-s * 0.55, s * 0.2);
      ctx.lineTo(-s * 1.05, s * 0.2);
      ctx.moveTo(s * 0.85, -s * 0.4);
      ctx.lineTo(s * 0.55, s * 0.2);
      ctx.lineTo(s * 1.05, s * 0.2);
      ctx.moveTo(-s * 0.45, s * 0.75);
      ctx.lineTo(s * 0.45, s * 0.75);
      ctx.stroke();
      break;

    case 'clean_drhp':
      // Verified document check
      ctx.strokeRect(-s * 0.62, -s * 0.82, s * 1.24, s * 1.64);
      ctx.beginPath();
      ctx.moveTo(-s * 0.32, s * 0.05);
      ctx.lineTo(-s * 0.05, s * 0.36);
      ctx.lineTo(s * 0.38, -s * 0.28);
      ctx.stroke();
      break;

    case 'promoter_hold':
    case 'debt_free':
    case 'customer_trust':
    case 'steady_retail':
      // Shield check
      ctx.beginPath();
      ctx.moveTo(0, -s * 0.85);
      ctx.lineTo(s * 0.78, -s * 0.45);
      ctx.lineTo(s * 0.62, s * 0.35);
      ctx.lineTo(0, s * 0.88);
      ctx.lineTo(-s * 0.62, s * 0.35);
      ctx.lineTo(-s * 0.78, -s * 0.45);
      ctx.closePath();
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(-s * 0.28, s * 0.02);
      ctx.lineTo(-s * 0.04, s * 0.28);
      ctx.lineTo(s * 0.34, -s * 0.22);
      ctx.stroke();
      break;

    case 'low_qib':
      // Downward empty bar
      ctx.beginPath();
      ctx.moveTo(-s * 0.8, -s * 0.55);
      ctx.lineTo(s * 0.75, s * 0.55);
      ctx.moveTo(s * 0.28, s * 0.55);
      ctx.lineTo(s * 0.75, s * 0.55);
      ctx.lineTo(s * 0.75, s * 0.05);
      ctx.stroke();
      break;

    case 'ofs_100':
      // Exit door + outward arrow
      ctx.strokeRect(-s * 0.75, -s * 0.78, s * 0.9, s * 1.56);
      ctx.beginPath();
      ctx.moveTo(-s * 0.05, 0);
      ctx.lineTo(s * 0.88, 0);
      ctx.moveTo(s * 0.5, -s * 0.38);
      ctx.lineTo(s * 0.88, 0);
      ctx.lineTo(s * 0.5, s * 0.38);
      ctx.stroke();
      break;

    case 'hype_gmp':
      // Flickering flame trap
      ctx.beginPath();
      ctx.moveTo(0, -s * 0.9);
      ctx.quadraticCurveTo(s * 0.85, -s * 0.1, s * 0.55, s * 0.62);
      ctx.quadraticCurveTo(0, s * 0.95, -s * 0.55, s * 0.62);
      ctx.quadraticCurveTo(-s * 0.85, -s * 0.1, 0, -s * 0.9);
      ctx.stroke();
      break;

    case 'overpriced_pe':
      // Cracked price tag
      ctx.beginPath();
      ctx.moveTo(-s * 0.8, 0);
      ctx.lineTo(-s * 0.15, -s * 0.75);
      ctx.lineTo(s * 0.8, -s * 0.75);
      ctx.lineTo(s * 0.8, s * 0.2);
      ctx.lineTo(s * 0.05, s * 0.78);
      ctx.closePath();
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(-s * 0.1, -s * 0.35);
      ctx.lineTo(s * 0.15, 0);
      ctx.lineTo(-s * 0.12, s * 0.35);
      ctx.stroke();
      break;

    case 'heavy_debt':
      // Heavy weight block
      ctx.beginPath();
      ctx.moveTo(-s * 0.45, -s * 0.55);
      ctx.lineTo(s * 0.45, -s * 0.55);
      ctx.lineTo(s * 0.82, s * 0.72);
      ctx.lineTo(-s * 0.82, s * 0.72);
      ctx.closePath();
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(0, -s * 0.75, s * 0.24, 0, Math.PI * 2);
      ctx.stroke();
      break;

    case 'related_party':
      // Broken link
      ctx.beginPath();
      ctx.moveTo(-s * 0.8, s * 0.4);
      ctx.lineTo(-s * 0.25, -s * 0.15);
      ctx.moveTo(s * 0.25, s * 0.15);
      ctx.lineTo(s * 0.8, -s * 0.4);
      ctx.moveTo(-s * 0.15, -s * 0.65);
      ctx.lineTo(s * 0.15, s * 0.65);
      ctx.stroke();
      break;

    case 'gmp_boost':
      // Lightning bolt
      ctx.beginPath();
      ctx.moveTo(s * 0.18, -s * 0.92);
      ctx.lineTo(-s * 0.55, s * 0.06);
      ctx.lineTo(s * 0.05, s * 0.06);
      ctx.lineTo(-s * 0.22, s * 0.92);
      ctx.lineTo(s * 0.58, -s * 0.12);
      ctx.lineTo(-s * 0.02, -s * 0.12);
      ctx.closePath();
      ctx.fill();
      break;

    case 'stoploss_shield':
      // Forcefield diamond ring
      ctx.beginPath();
      ctx.arc(0, 0, s * 0.78, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(0, 0, s * 0.32, 0, Math.PI * 2);
      ctx.fill();
      break;

    case 'drhp_lens':
      // Magnifying eye
      ctx.beginPath();
      ctx.arc(-s * 0.15, -s * 0.15, s * 0.58, 0, Math.PI * 2);
      ctx.moveTo(s * 0.28, s * 0.28);
      ctx.lineTo(s * 0.85, s * 0.85);
      ctx.stroke();
      break;

    default:
      // Crisp geometric alert / star fallback
      ctx.beginPath();
      ctx.moveTo(0, -s * 0.8);
      ctx.lineTo(s * 0.78, s * 0.68);
      ctx.lineTo(-s * 0.78, s * 0.68);
      ctx.closePath();
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, -s * 0.25);
      ctx.lineTo(0, s * 0.22);
      ctx.stroke();
      break;
  }

  ctx.restore();
}
