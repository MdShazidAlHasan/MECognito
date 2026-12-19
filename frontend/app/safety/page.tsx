import Link from "next/link";

const RULES = [
  {
    title: "Be respectful",
    body: "Do not harass, threaten, bully, or target anyone with hate speech or slurs.",
  },
  {
    title: "Protect your own privacy",
    body: "Never share personal phone numbers, passwords, addresses, or sensitive photos. Assume messages could be screenshotted or copied by the other person.",
  },
  {
    title: "No spam or scams",
    body: "Automated flooding, unsolicited promotions, phishing links, and impersonation are strictly prohibited.",
  },
  {
    title: "Use Report and Block",
    body: "If someone makes you uncomfortable, click Disconnect or Next Stranger immediately, and use Block or Report to help keep the space safe.",
  },
];

export default function SafetyPage() {
  return (
    <div className="mx-auto w-full max-w-3xl px-4 py-10 space-y-10">
      <section className="space-y-5">
        <div className="space-y-2">
          <h1 className="text-3xl font-bold text-white">
            Community Guidelines
          </h1>
          <p className="text-sm text-slate-400">
            Simple rules so everyone can have safe, genuine conversations.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          {RULES.map((rule) => (
            <div
              key={rule.title}
              className="rounded-2xl border border-white/10 bg-[#11131b]/95 p-5"
            >
              <h2 className="text-base font-semibold text-white">
                {rule.title}
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-400">
                {rule.body}
              </p>
            </div>
          ))}
        </div>
      </section>

      <section id="privacy" className="space-y-5 scroll-mt-20">
        <div className="space-y-2">
          <h2 className="text-2xl font-bold text-white">Privacy Policy</h2>
          <p className="text-sm text-slate-400">
            Minimal data collection, temporary sessions, and clear limits.
          </p>
        </div>

        <div className="space-y-4 rounded-2xl border border-white/10 bg-[#11131b]/95 p-6 text-sm leading-relaxed text-slate-300">
          <div>
            <h3 className="font-semibold text-white">
              1. Temporary Guest Sessions
            </h3>
            <p className="mt-1 text-slate-400">
              MECognito issues a temporary, short-lived session cookie
              containing a random token. Only a cryptographic hash of the token
              is stored on the server; no real name, email, or password is
              required.
            </p>
          </div>

          <div>
            <h3 className="font-semibold text-white">
              2. Stored Conversations &amp; Moderation
            </h3>
            <p className="mt-1 text-slate-400">
              Chat messages are stored in the platform database linked only to
              your temporary anonymous session ID and conversation ID so
              conversations and abuse reports can be reviewed for safety.
            </p>
          </div>

          <div>
            <h3 className="font-semibold text-white">
              3. Security Limitations
            </h3>
            <p className="mt-1 text-slate-400">
              Conversations are not end-to-end encrypted, and the platform
              cannot prevent another visitor from taking screenshots or copying
              text. Avoid sharing personally identifiable information.
            </p>
          </div>
        </div>
      </section>

      <div className="flex flex-wrap gap-3">
        <Link
          href="/chat"
          className="inline-flex rounded-xl bg-gradient-to-r from-[#ff3347] to-[#e11d48] px-4 py-2 text-sm font-medium text-white shadow-md shadow-[#ff3347]/20 hover:from-[#ff4759] hover:to-[#f43f5e]"
        >
          Go to Chat
        </Link>
        <Link
          href="/"
          className="inline-flex rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm font-medium text-slate-200 hover:bg-white/10"
        >
          Back to Home
        </Link>
      </div>
    </div>
  );
}
