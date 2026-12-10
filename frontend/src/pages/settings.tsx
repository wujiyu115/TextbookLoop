import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CheckCircle2, UserRoundX } from "lucide-react"
import { useState } from "react"
import { toast } from "sonner"
import { api } from "@/api"
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Switch, Textarea } from "@/components/ui"

const SCRIPT = `(function () {
  const key = Object.keys(localStorage).find(k => /^ND_UC_AUTH-[^&]+&[^&]+&token$/.test(k));
  if (!key) return console.error("未找到登录凭据");
  const data = JSON.parse(localStorage.getItem(key));
  const { access_token, mac_key, diff } = JSON.parse(data.value);
  console.log(JSON.stringify({ access_token, mac_key, diff }));
})();`

export default function SettingsPage() {
    const qc = useQueryClient()
    const query = useQuery({ queryKey: ["settings"], queryFn: api.settings })
    const [token, setToken] = useState("")
    const save = useMutation({
        mutationFn: () => api.saveToken(token),
        onSuccess: (data) => { toast.success(data.message); setToken(""); qc.invalidateQueries({ queryKey: ["settings"] }) },
        onError: (error: Error) => toast.error(error.message),
    })
    const settings = query.data
    if (!settings) return <div className="py-20 text-center text-muted-foreground">正在读取设置…</div>
    return <div className="space-y-6">
        <div><h1 className="text-2xl font-bold">设置</h1><p className="text-sm text-muted-foreground">管理登录凭据、下载选项与存储目录</p></div>
        <div className="grid gap-4 lg:grid-cols-2">
            <Card><CardHeader><div className="flex items-center justify-between"><CardTitle>登录凭据</CardTitle><Badge className={settings.logged_in ? "text-green-600" : "text-amber-600"}>{settings.logged_in ? <><CheckCircle2 className="mr-1 h-3 w-3"/>已登录</> : <><UserRoundX className="mr-1 h-3 w-3"/>未登录</>}</Badge></div></CardHeader>
                <CardContent className="space-y-4"><p className="text-sm text-muted-foreground">公开教材通常无需登录；私有资源需要有效的 Access Token。</p><Textarea value={token} onChange={e => setToken(e.target.value)} placeholder={'粘贴包含 access_token、mac_key、diff 的 JSON'}/><div className="flex justify-end gap-2"><Button variant="outline" onClick={() => { setToken(""); api.saveToken("").then(() => qc.invalidateQueries({queryKey:["settings"]})) }}>清除凭据</Button><Button disabled={!token || save.isPending} onClick={() => save.mutate()}>保存凭据</Button></div><details className="text-sm"><summary className="cursor-pointer text-muted-foreground">如何获取凭据？</summary><p className="mt-3 text-muted-foreground">登录国家中小学智慧教育平台后，在浏览器开发者工具控制台执行：</p><Textarea className="mt-2 min-h-40 font-mono text-xs" readOnly value={SCRIPT}/></details></CardContent>
            </Card>
            <Card><CardHeader><CardTitle>下载与存储</CardTitle></CardHeader><CardContent className="space-y-5"><label className="flex items-center justify-between text-sm"><span>默认添加 PDF 章节书签</span><Switch checked={settings.bookmarks} onCheckedChange={value => api.updateSettings(value).then(() => qc.invalidateQueries({queryKey:["settings"]}))}/></label><div><div className="mb-1 text-xs text-muted-foreground">数据目录</div><div className="rounded-md bg-muted p-3 text-sm">{settings.data_dir}</div></div><div><div className="mb-1 text-xs text-muted-foreground">教材目录</div><div className="rounded-md bg-muted p-3 text-sm">{settings.downloads_dir}</div></div><Badge>版本 {settings.version}</Badge></CardContent></Card>
        </div>
    </div>
}
