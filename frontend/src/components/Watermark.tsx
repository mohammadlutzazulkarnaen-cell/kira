export function Watermark() {
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-2 z-40 flex justify-center px-4">
      <span className="select-none rounded-full bg-kira-black/70 px-3 py-1 text-[11px] font-light tracking-[0.14em] text-zinc-300 opacity-50 backdrop-blur-sm">
        Kira by Mohammad Lutza Zulkarnaen
      </span>
    </div>
  );
}
