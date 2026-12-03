export function AuroraBackground() {
  return (
    <div className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-[#060a16]">
      <div className="animate-aurora-1 absolute -left-32 -top-32 h-[34rem] w-[34rem] rounded-full bg-cyan-500/20 blur-[120px]" />
      <div className="animate-aurora-2 absolute -right-24 top-1/4 h-[30rem] w-[30rem] rounded-full bg-indigo-600/25 blur-[130px]" />
      <div className="animate-aurora-1 absolute bottom-0 left-1/3 h-[28rem] w-[28rem] rounded-full bg-teal-500/15 blur-[120px]" />
    </div>
  );
}
