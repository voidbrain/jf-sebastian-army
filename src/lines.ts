// The lines of a stream, none longer than a limit: whoever sends one without an end cannot fill the memory.

/** Gives each line without its end; `onTooLong` is told once of a longer one, and the rest of it is passed over. */
export function readLines(
  input: NodeJS.ReadableStream,
  maxBytes: number,
  onLine: (line: string) => void,
  onTooLong: () => void,
): void {
  let pieces: Buffer[] = [];
  let size = 0;
  const take = (piece: Buffer) => {
    if (size > maxBytes) return;
    size += piece.length;
    if (size <= maxBytes) pieces.push(piece);
    else {
      pieces = [];
      onTooLong();
    }
  };
  const end = () => {
    const line = size <= maxBytes ? Buffer.concat(pieces).toString('utf8') : undefined;
    pieces = [];
    size = 0;
    if (line !== undefined) onLine(line);
  };
  input.on('data', (chunk: Buffer) => {
    let from = 0;
    for (let to = chunk.indexOf(10); to !== -1; to = chunk.indexOf(10, from)) {
      take(chunk.subarray(from, to));
      end();
      from = to + 1;
    }
    take(chunk.subarray(from));
  });
  // The last line may have no end.
  input.on('end', () => size && end());
}
