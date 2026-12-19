import Link from "next/link";

export default function AboutPage() {
  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-10 space-y-6">
      <div className="space-y-2">
        <h1 className="text-3xl font-bold text-white">About MECognito</h1>
        <p className="text-sm text-slate-400">
          Stay unknown. Feel connected.
        </p>
      </div>

      <div className="space-y-4 rounded-2xl border border-white/10 bg-[#11131b]/95 p-6 text-sm leading-relaxed text-slate-300">
        <p>
          <strong className="text-white">MECognito</strong> is an anonymous,
          real-time 1-to-1 chatting platform initially designed for the
          Mymensingh Engineering College (MEC) community.
        </p>
        <p>
          You do not need to create an account or log in. When you open the
          site, you receive a temporary anonymous identity, choose optional
          interests, and click <strong className="text-white">Find a Stranger</strong>{" "}
          to start a private conversation.
        </p>
        <p className="rounded-xl border border-[#ff3b4e]/25 bg-[#ff3347]/10 p-3.5 text-xs text-rose-200">
          <strong>Important note:</strong> Without institutional email
          verification, MECognito cannot guarantee that every visitor is an MEC
          student. Anyone with the website URL can join, and department or batch
          details are self-reported.
        </p>
      </div>

      <div>
        <Link
          href="/"
          className="inline-flex rounded-xl bg-gradient-to-r from-[#ff3347] to-[#e11d48] px-4 py-2 text-sm font-medium text-white shadow-md shadow-[#ff3347]/20 hover:from-[#ff4759] hover:to-[#f43f5e]"
        >
          Back to Home
        </Link>
      </div>
    </div>
  );
}
