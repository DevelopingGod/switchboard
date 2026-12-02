/** Switchboard's own test runs (M4.5b, ADR 0024): Settings → Projects and the diff review. Its own module, so
 * only the routes that show test results ship it. */
import { lookup, type Leaves, type Vars } from "./strings";

export const testsStrings = {
  settings: {
    title: "Tests",
    lead: "After an agent's last step, Switchboard runs this command itself on a throwaway copy of the job's work and shows the result next to what the agent said. It never approves or rejects anything by itself.",
    command: "Test command",
    placeholder: "e.g. npm test",
    help: "One command, no pipes or &&. It runs without a shell, with your existing installs and nothing installed.",
    suggested: "Suggested: {command} — {why}",
    useThis: "Use this",
    noSuggestion: "No test command found in this project's files. Enter one if it has tests.",
    unchecked: "Couldn't read the project's files to suggest a command.",
    save: "Save",
    clear: "Turn off",
    saved: "Test command saved",
    cleared: "Switchboard won't run the tests for this project",
    network: "Tests may use the network",
    networkOff: "Off: tests run with no network.",
    networkOn: "On: tests can reach the internet. The rest of the lock-down still applies, and nothing is installed.",
    none: "No test command: Switchboard won't run the tests.",
  },
  review: {
    title: "Tests",
    running: "Switchboard is running the tests ({command})…",
    queued: "Waiting to run the tests: two runs are going already.",
    agentSaid: "{step} said:",
    agentSaidNoStep: "The agent said:",
    noClaim: "The agent didn't say anything about tests.",
    ran: "Switchboard ran {command}:",
    status: {
      passed: "passed",
      failed: "failed",
      no_tests: "no tests ran",
      timeout: "timed out",
      error: "ended without an exit code",
      not_run: "couldn't run",
      not_set: "not run",
    },
    counts: "{failed} failed, {passed} passed of {total}",
    countsPassed: "{passed} of {total} passed",
    mismatch: "The agent's words don't match Switchboard's run. Check the changes before approving.",
    notSet: "No test command for this project, so Switchboard didn't run the tests.",
    setOne: "Set one in Settings → Projects",
    depsChanged: "The agent added or changed a dependency ({files}). Switchboard's test run used your existing installs and couldn't install it offline, so this result may not reflect the change.",
    readOnly: "The tests tried to write into {folders}, which Switchboard keeps read-only. This result may not reflect the code.",
    isolation: {
      sandbox: "Ran in a locked-down copy: {network}.",
      "network-only": "Ran in a copy with no network, but not otherwise isolated on this machine ({reason}).",
      none: "Not isolated on this machine ({reason}).",
    },
    networkOff: "no network",
    networkOn: "with network (you allowed it)",
    output: "Output (last lines)",
    again: "Run tests again",
    againStarted: "Running the tests again",
    never: "This never approves or rejects the job: you decide.",
    duration: "{s} s",
  },
};

export type TestsKey = Leaves<typeof testsStrings>;
export const tTests = (key: TestsKey, vars?: Vars) => lookup(testsStrings, key, vars);
