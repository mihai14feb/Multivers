import { Check, CircleAlert, LoaderCircle } from "lucide-react";
import type { Job } from "@/lib/types";
import { Icon } from "./icon";
import { ProgressBar } from "./readout";

/** Progresul live al job-urilor unei piese. Pasul fiecăruia vine de la server. */
export function JobProgress({ jobs, title, nameOf }: { jobs: Job[]; title: string; nameOf: (job: Job) => string }) {
  if (jobs.length === 0) return null;
  const total = Math.round(jobs.reduce((sum, j) => sum + (j.status === "done" ? 100 : j.progress), 0) / jobs.length);
  return (
    <section className="bt-card mv-jobs" aria-label={title}>
      <div className="mv-jobs__head">
        <h2 className="mv-h2">{title}</h2>
        <span className="mv-jobs__pct">{total} %</span>
      </div>
      <ProgressBar value={total} label={title} />
      <ol className="mv-steps">
        {jobs.map((job) => <JobRow key={job.id} job={job} name={nameOf(job)} />)}
      </ol>
    </section>
  );
}

function JobRow({ job, name }: { job: Job; name: string }) {
  const state = { queued: "", running: " is-active", done: " is-done", failed: " is-failed" }[job.status];
  const icon = { queued: null, running: <Icon as={LoaderCircle} spin />, done: <Icon as={Check} />, failed: <Icon as={CircleAlert} /> }[job.status];
  const text = job.status === "failed" ? (job.error ?? "A eșuat") : job.status === "queued" ? "În coadă" : job.status === "done" ? "Gata" : job.step;
  return (
    <li className={`mv-step${state}`}>
      <span className="mv-step__icon">{icon}</span>
      <span>{name} <small key={text}>{text}</small></span>
      <span className="mv-step__meta">{job.status === "running" && <><ProgressBar value={job.progress} label={name} /><span data-p>{job.progress} %</span></>}</span>
    </li>
  );
}
