import { useEffect, useRef, useState } from "react";
import { Pause, Play, RefreshCw, SkipBack, SkipForward } from "lucide-react";
import { S } from "@/shared/strings.generated";
import { SettingsBlock } from "@/shared/SettingsNav";
import { Button, InlineError } from "@/shared/ui";
import { MotionPresence, Presence } from "@/shared/MotionPresence";
import { api } from "@/studio/api";
import { RemoteSleepMenu, speedLabel } from "@/listen/PlayerViews";
import { usePlayer } from "@/listen/player";
import { useClockReader } from "@/listen/clock";
import { useListenBook } from "@/listen/source";
import { remoteSleepCommand, remoteSleepMode } from "@/listen/sleep";
import { DeviceIcon, RemoteVolume, useRemoteCommand, useRemotePhones, type RemotePhone } from "./RemotePhone";

function DeviceControls({ phone, receivedAt }: { phone: RemotePhone; receivedAt: number }) {
  const command = useRemoteCommand();
  const player = usePlayer();
  const latest = useRef(player);
  latest.current = player;
  const handoff = useRef<{ track: typeof player.track; playing: boolean } | null>(null);
  const finishHandoff = (ok: boolean) => {
    const sent = handoff.current;
    handoff.current = null;
    if (!sent || latest.current.track !== sent.track) return;
    if (ok) latest.current.close();
    else if (sent.playing) latest.current.resume();
  };
  const readPosition = useClockReader();
  const book = useListenBook(player.track?.bookId);
  const owner = typeof book.data?.remote === "object" ? book.data.remote.device : undefined;
  const canLoad = !!player.track && (phone.via === "cast" || (phone.via === "peer" ? owner === phone.device : phone.stream || phone.books.includes(player.track.bookId)));
  const [waiting, setWaiting] = useState("");
  const [problem, setProblem] = useState("");
  const ack = phone.acks.find((item) => item.id === waiting);
  useEffect(() => {
    if (!waiting) return;
    if (ack) { setWaiting(""); finishHandoff(ack.ok); if (!ack.ok) setProblem(ack.message || S.s_khong_lam_duoc_lenh_nay_9dea7638); return; }
    // A queued phone command expires on the server after 15 seconds.
    const timer = window.setTimeout(() => { setWaiting(""); finishHandoff(false); setProblem(S.s_khong_lam_duoc_lenh_nay_9dea7638); }, 16_000);
    return () => window.clearTimeout(timer);
  }, [waiting, ack]);
  const busy = command.isPending || !!waiting;
  const send = async (body: Parameters<typeof command.mutate>[0]["command"]) => {
    if (busy) return;
    setProblem("");
    try {
      const reply = await command.mutateAsync({ device: phone.device, command: body });
      if (phone.via === "remote" && reply.id) setWaiting(reply.id);
    } catch (error) { setProblem((error as Error).message); }
  };
  const hasBook = !!phone.bookId && phone.chapterId !== null;
  const load = async () => {
    if (!player.track || busy) return;
    handoff.current = { track: player.track, playing: player.playing };
    player.pause();
    try {
      const reply = await command.mutateAsync({ device: phone.device, command: { action: "load", bookId: player.track.bookId,
        chapterId: player.track.chapterId, seconds: readPosition().time, record: phone.via === "cast" ? player.track.recordId : undefined } });
      if (phone.via === "remote" && reply.id) setWaiting(reply.id);
      else finishHandoff(true);
    } catch (error) { setProblem((error as Error).message); finishHandoff(false); }
  };
  return <section aria-label={phone.name} className="space-y-2 border-b border-line py-3 last:border-0">
    <div className="flex items-start gap-2"><DeviceIcon kind={phone.kind} className="mt-1 size-4 shrink-0" />
      <div className="min-w-0 break-words"><h3 className="text-sm font-medium">{phone.name}</h3>
        <p className="text-xs text-fg-2">{hasBook ? `${phone.chapterTitle} · ${phone.bookTitle}` : S.s_chua_co_gi_adba6b1d}</p></div>
    </div>
    <MotionPresence open={busy}><p role="status" className="text-xs text-fg-2">{S.s_dang_cho_4257d45b}</p></MotionPresence>
    <MotionPresence open={Boolean(problem)}><p role="alert" className="text-sm text-danger">{problem}</p></MotionPresence>
    <MotionPresence open={canLoad}><Button size="sm" disabled={busy} onClick={() => void load()}>{S.s_phat_tren_0_1_757da6a7(phone.name, "")}</Button></MotionPresence>
    <MotionPresence open={hasBook}><div className="flex flex-wrap items-center gap-2">
      <Button size="sm" icon={SkipBack} disabled={busy} onClick={() => void send({ action: "previous" })}>{S.s_chuong_truoc_4750f9e9}</Button>
      <Button size="sm" disabled={busy} onClick={() => void send({ action: "skip", seconds: -15 })}>{S.s_lui_0_giay_tren_1_6411e9f1(15, phone.name)}</Button>
      <Button size="sm" disabled={busy} onClick={() => void send({ action: "skip", seconds: 15 })}>{S.s_toi_0_giay_tren_1_d0423a29(15, phone.name)}</Button>
      <Button size="sm" icon={phone.playing ? Pause : Play} disabled={busy} onClick={() => void send({ action: phone.playing ? "pause" : "play" })}>
        {phone.playing ? S.s_tam_dung_67635815 : S.s_phat_343e7e48}
      </Button>
      <Button size="sm" icon={SkipForward} disabled={busy} onClick={() => void send({ action: "next" })}>{S.s_chuong_sau_17d1bd20}</Button>
      {phone.via === "cast" && <>
        <RemoteSleepMenu sleep={remoteSleepMode(phone.sleep, receivedAt)} name={phone.name}
          onSet={(request) => { if (!busy) void send(remoteSleepCommand(request)); }} />
        <Presence>{phone.volume != null && phone.capabilities?.volume !== false && <RemoteVolume value={phone.volume} disabled={busy}
          onCommit={(level) => void send({ action: "volume", level })} />}</Presence>
        <span className="text-xs text-fg-2">{speedLabel(1)}</span>
      </>}
    </div></MotionPresence>
  </section>;
}

/** Device-by-device controls stay reachable when every renderer is paused or idle. */
export function RemoteDevicesPanel() {
  const query = useRemotePhones();
  const [searching, setSearching] = useState(false);
  const [problem, setProblem] = useState("");
  const scan = async () => {
    if (searching) return;
    setSearching(true); setProblem("");
    try { await api("/api/cast/scan", { method: "POST" }); await new Promise((resolve) => window.setTimeout(resolve, 2500)); await query.refetch(); }
    catch (error) { setProblem((error as Error).message); }
    finally { setSearching(false); }
  };
  return <SettingsBlock title={S.s_phat_tren_681e16e1} id="remote-players">
    <div className="py-3">
      <InlineError open={Boolean(problem || query.error)} message={problem || (query.error as Error | null)?.message || ""} onRetry={() => void scan()} />
      {query.data?.phones.map((phone) => <DeviceControls key={phone.device} phone={phone} receivedAt={query.data.receivedAt} />)}
      <MotionPresence open={Boolean(query.data && !query.data.phones.length)}><p className="text-sm text-fg-2">{S.s_chua_thay_thiet_bi_192c6e9e}</p></MotionPresence>
      <Button size="sm" className="edge-start-action" icon={RefreshCw} loading={searching} onClick={() => void scan()}>{S.s_tim_lai_635fcbe8}</Button>
    </div>
  </SettingsBlock>;
}
