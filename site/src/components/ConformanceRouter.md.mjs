/**
 * ConformanceRouter: dropped on purpose.
 *
 * It renders nothing: it is a script that sends a link written against the
 * old single conformance page (`#<domain>`, `#<domain>--<row>`) to the topic
 * page that holds it now. A fragment means nothing in a Markdown copy, and the
 * index's copy lists every topic page by its own address.
 */
import { markdownFor } from '../lib/agent-md/types.mjs';

export default markdownFor({
  tag: 'ConformanceRouter',
  props: ['lang'],
  toMarkdown: () => '',
});
