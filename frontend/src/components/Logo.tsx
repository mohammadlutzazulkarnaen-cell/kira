export function Logo({ size = 36 }: { size?: number }) {
  return (
    <div className="flex items-center gap-3">
      <div
        className="relative flex items-center justify-center rounded-xl bg-gradient-to-br from-kira-orange to-[#c94f00] shadow-glow"
        style={{ width: size, height: size }}
      >
        <svg viewBox="0 0 24 24" width={size * 0.62} height={size * 0.62} fill="none" aria-hidden="true">
          <path d="M6 4v16" stroke="#0b0b0b" strokeWidth="2.6" strokeLinecap="round" />
          <path d="M18 4L8.5 12 18 20" stroke="#0b0b0b" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="19.5" cy="6" r="1.6" fill="#0b0b0b" />
        </svg>
      </div>
      <div className="leading-tight">
        <div className="text-lg font-semibold tracking-[0.3em] text-white">KIRA</div>
        <div className="text-[10px] uppercase tracking-[0.24em] text-zinc-500">Desktop Agent</div>
      </div>
    </div>
  );
}
