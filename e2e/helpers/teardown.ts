/* Removes the E2E stack and its in-memory database after the run. */
import { compose } from "./stack";

export default function teardown(): void {
  compose("down", "--volumes", "--remove-orphans");
}
