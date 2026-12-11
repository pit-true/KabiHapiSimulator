using System;
using System.IO;
using System.Linq;
using System.Drawing;
using System.Threading;
using System.Collections.Generic;
using static NxInterface.NxCommand;

static class Greevil
{
    static readonly Dictionary<string, Bitmap> references = new Dictionary<string, Bitmap>();
    static string folder;
    static Bitmap Frame()
    {
        using (var capture = GetCapture()) return new Bitmap(capture, 1280, 720);
    }

    static bool Light(Color c) => c.R > 132 && c.G > 132 && c.B > 132;
    static bool Red(Color c) => c.R > 90 && c.R > c.G + 50 && c.R > c.B + 45;
    static bool Bar(Color c) => c.G > c.B + 45 || Red(c);
    static int Count(Bitmap b, int x, int y, int w, int h, Func<Color,bool> test, int step = 2)
    {
        int n = 0;
        for (int j = y; j < y+h; j += step)
            for (int i = x; i < x+w; i += step)
                if (test(b.GetPixel(i,j))) n++;
        return n;
    }
    static bool Label(Bitmap b, string name, int x, int y)
    {
        var r = references[name];
        for (int dy = -2; dy <= 2; dy += 2)
        for (int dx = -2; dx <= 2; dx += 2)
        {
            int common = 0, total = 0;
            for (int j = 2; j < r.Height-2; j += 3)
            for (int i = 2; i < r.Width-2; i += 3)
            {
                bool a = Light(r.GetPixel(i,j)), v = Light(b.GetPixel(x+dx+i,y+dy+j));
                if (a || v) total++;
                if (a && v) common++;
            }
            if (common > 12 && common > .68 * total) return true;
        }
        return false;
    }
    static bool Pink(Color c) => (c.R>115 && c.R>c.G+20 && c.R>c.B+15) || (c.R>175 && c.G>160 && c.B>160);
    static bool Party(Bitmap b) => Label(b,"party",132,565) && Label(b,"partyBack",955,596);
    static bool Commands(Bitmap b) => Label(b,"commands",164,559);
    static bool MainAt(Bitmap b,int row) =>
        Label(b,"espeonHud",127-24*row,80+97*row) ||
        Label(b,"ursaringHud",127-24*row,80+97*row);
    static int HealthPercent(Bitmap b,int row)
    {
        int x=row==0?177:152, y=row==0?115:212;
        int filled=0;
        for(int i=0;i<232;i++)
            if(Bar(b.GetPixel(x+i,y))) filled++;
        return (100*filled+116)/232;
    }
    static void Tap(HAT h) => Press(h==HAT.TOP?Direction.DOWN:h==HAT.BTM?Direction.UP:h==HAT.LEFT?Direction.LEFT:Direction.RIGHT,.08,1.15);
    static void A(double wait = .65) => Press(Button.A,.1,wait);
    static int Cursor(Bitmap b)
    {
        // The highlight pulses. Read the long horizontal border, clear of portraits and text.
        int[] top={100,349,72,195,321,445,585};
        int[] sideY={145,388,100,225,350,475,603};
        int found=-1;
        Func<Color,bool> white=c=>c.R>120 && c.G>120 && c.B>120 && Math.Abs(c.R-c.B)<18;
        for(int i=0;i<top.Length;i++)
        {
            int x=i<2?250:i==6?955:730, side=i<2?553:i==6?1145:1204;
            bool horizontal=Enumerable.Range(top[i]-2,5).Any(y=>Count(b,x,y,160,1,white)>72);
            bool vertical=Enumerable.Range(side-2,5).Any(k=>Count(b,k,sideY[i],1,20,white)>8);
            if(!horizontal || !vertical) continue;
            if(found>=0) return -1;
            found=i;
        }
        return found;
    }
    static bool Alive(Bitmap b,int slot)
    {
        int[] barY = {202,452,139,263,389,513};
        return Count(b,slot<2 ? 271 : 745,barY[slot]-2,238,5,Bar,1)>=3;
    }
    static bool GoSlot(int target, Func<Bitmap,bool> prompt)
    {
        for(int tries=0;tries<32;tries++)
        {
            using(var b=Frame())
            {
                if(!prompt(b)) return false;
                int pos=Cursor(b);
                if(pos==target)
                {
                    Thread.Sleep(900);
                    using(var check=Frame())
                    {
                        if(!prompt(check) || Cursor(check)!=target || !Alive(check,target)) continue;
                        Record(check,"selected-"+target+"-"+tries);
                        return true;
                    }
                }
                if(pos<0){Thread.Sleep(110);continue;}
                // Enter the desired left card from the corresponding reserve row.
                HAT direction;
                if(pos==6) direction=HAT.TOP;
                else if(target<2 && pos>=2)
                {
                    int entrance=target==0?2:3;
                    direction=pos==entrance?HAT.LEFT:pos>entrance?HAT.TOP:HAT.BTM;
                }
                else if(target<2) direction=target==0?HAT.TOP:HAT.BTM;
                else if(pos<2) direction=HAT.RIGHT;
                else direction=pos<target?HAT.BTM:HAT.TOP;
                // Stick Y is inverted by the Wii adapter used by XDSeedSorter+.
                var stick=direction==HAT.TOP?Direction.DOWN:direction==HAT.BTM?Direction.UP:
                          direction==HAT.RIGHT?Direction.RIGHT:Direction.LEFT;
                Press(stick,.075,.65);
                Thread.Sleep(1800);
            }
        }
        return false;
    }
    static bool Replacement(Bitmap b)
    {
        if(!Party(b) || (Alive(b,0) && Alive(b,1))) return false;
        int slot=Enumerable.Range(2,4).FirstOrDefault(i=>Alive(b,i));
        if(slot<2 || !GoSlot(slot,Party)) return false;
        A();
        using(var menu=Frame())
        {
            // The submenu stays at bottom right on the battle party screen.
            if(!(Label(menu,"switch",846,511) || Label(menu,"send",846,511)) || Count(menu,805,512,38,32,Red)<8) return false;
        }
        A(1);
        using(var after=Frame())
            if(Party(after) || Label(after,"switch",846,511)) return false;
        Console.WriteLine("後続に右列"+(slot-1)+"段目を選択");
        return true;
    }
    static bool SelectGrid(int target,Func<Bitmap,bool> screen)
    {
        for(int n=0;n<8;n++)
        using(var b=Frame())
        {
            if(!screen(b)) return false;
            int slot=-1;
            for(int i=0;i<4;i++)
                if(Count(b,132+(i%2)*325,562+(i/2)*42,34,28,Red)>8) slot=i;
            Console.WriteLine("選択 "+slot+" → "+target);
            if(slot<0){Thread.Sleep(150);continue;}
            if(slot==target){A();return true;}
            if(slot%2!=target%2) Tap(target%2==0?HAT.LEFT:HAT.RIGHT);
            else Tap(target<2?HAT.TOP:HAT.BTM);
        }
        return false;
    }
    static bool Heal(int target)
    {
        if(!SelectGrid(1,Commands)) return false;
        Thread.Sleep(900);
        return Potion(target);
    }
    static bool Potion(int target)
    {
        using(var current=Frame()) if(Label(current,"balls",253,61)) Tap(HAT.LEFT);
        using(var bag=Frame())
        {
            if(!Label(bag,"bag",345,65) || !Label(bag,"potion",144,212)
                || Count(bag,109,210,34,31,Red)<8) return false;
        }
        A();
        using(var use=Frame())
            if(!Label(use,"use",798,405) || Count(use,760,409,36,30,Red)<8) return false;
        A(1.5);
        Func<Bitmap,bool> prompt=b=>Label(b,"healParty",134,564) && Label(b,"partyBack",955,596);
        return HealParty(target,prompt);
    }
    static bool HealParty(int target,Func<Bitmap,bool> prompt)
    {
        if(target<0)
        using(var list=Frame())
        {
            if(!prompt(list)) return false;
            int[] low=Enumerable.Range(0,2).Where(i=>Alive(list,i) && !Bar(list.GetPixel(455,i==0?202:452))).ToArray();
            if(low.Length!=1) return false;
            target=low[0];
        }
        if(!GoSlot(target,prompt)) return false;
        A(1.3);
        using(var healed=Frame())
        {
            Record(healed,"heal-"+target);
            if(!Label(healed,"healed",452,470)) return false;
        }
        A(1);
        return true;
    }
    static bool MoveOn(bool espeon, string species, int row, bool weak=false)
    {
        if(!SelectGrid(0,Commands)) return false;
        Func<Bitmap,bool> moves = b=>espeon ? Label(b,"psychic",493,558) : Label(b,"return",172,558);
        if(!SelectGrid(weak?3:espeon?1:0,moves)) return false;
        for(int i=0;i<12;i++)
        using(var target=Frame())
        {
            if(!Label(target,species,868+22*row,82+98*row)) return false;
            int top=Count(target,835,68,290,12,Pink);
            int bottom=Count(target,860,166,290,12,Pink);
            if((row==0?top:bottom)>32){A();return true;}
            if((row==0?bottom:top)>32) Tap(row==0?HAT.TOP:HAT.BTM);
            else Thread.Sleep(100);
        }
        return false;
    }
    static bool SnagLast(int zap)
    {
        if(!SelectGrid(1,Commands)) return false;
        Thread.Sleep(900);
        using(var bag=Frame()) if(Label(bag,"bag",345,65)) Tap(HAT.RIGHT);
        using(var balls=Frame())
        {
            if(!Label(balls,"balls",253,61) || !Label(balls,"masterBall",144,212) ||
               Count(balls,109,210,34,31,Red)<8) return false;
            Record(balls,"master-ball");
        }
        A(1);
        using(var menu=Frame())
            if(!Label(menu,"use",798,405) || Count(menu,760,409,36,30,Red)<8) return false;
        A(1.5);
        using(var target=Frame())
        {
            if(!Label(target,"zapdos",868+22*zap,82+98*zap) ||
               Count(target,835+25*zap,68+98*zap,290,12,Pink)<=32) return false;
            Record(target,"snag-target");
        }
        A(1);
        return true;
    }
    static void Record(Bitmap b, string name) => b.Save(Path.Combine(folder,name+".png"));
    // Each batch is consumed once. Save the resulting screen before accepting another.
    static void InspectMenus(string directory)
    {
        string request=Path.Combine(directory,"menu-keys.txt");
        for(int batch=0;batch<300;batch++)
        {
            var until=DateTime.UtcNow.AddMinutes(3);
            while(!File.Exists(request) && DateTime.UtcNow<until) Thread.Sleep(125);
            if(!File.Exists(request)) return;
            string[] keys=File.ReadAllText(request).Trim().Split(' ');
            File.Delete(request);
            foreach(string key in keys)
            {
                if(key=="stop") return;
                if(key=="bag") {if(!SelectGrid(1,Commands)) return;}
                else if(key=="call") {if(!SelectGrid(3,Commands)) return;}
                else if(key=="A") A(1.1);
                else if(key=="B") Press(Button.B,.1,1.1);
                else if(key=="X") Press(Button.X,.1,1.1);
                else if(key=="Y") Press(Button.Y,.1,1.1);
                else if(key=="Z") Press(Button.ZR,.1,1.2);
                else if(key=="LT") Press(Button.L,.1,1.1);
                else if(key=="RT") Press(Button.R,.1,1.1);
                else if(key=="START") Press(Button.PLUS,.12,1.2);
                // Soft reset (B+X+START), same combo as XDSeedSorter+.
                else if(key=="RESET") Press(Button.PLUS, Button.X, Button.B, 1.00, 8.00);
                else if(key=="U") Tap(HAT.TOP);
                else if(key=="D") Tap(HAT.BTM);
                else if(key=="L") Tap(HAT.LEFT);
                else if(key=="R") Tap(HAT.RIGHT);
                else if(key=="wait") Thread.Sleep(1000);
                // Hold the stick for walking: HU:1.5 HD:2 HL:0.8 HR:1 (seconds). Stick Y is inverted.
                else if(key.Length>3 && key[0]=='H' && key[2]==':')
                {
                    double t=double.Parse(key.Substring(3),System.Globalization.CultureInfo.InvariantCulture);
                    var d=key[1]=='U'?Direction.DOWN:key[1]=='D'?Direction.UP:key[1]=='L'?Direction.LEFT:Direction.RIGHT;
                    Press(d,t,.4);
                }
                else if(key!="frame") return;
            }
            using(var b=Frame()) Record(b,"menu-"+batch.ToString("D3"));
        }
    }
    public static void Run()
    {
        folder=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                            "XD-Eevee","greevil",DateTime.Now.ToString("yyyyMMdd-HHmmss"));
        Directory.CreateDirectory(folder);
        try
        {
            foreach(var name in new[]{"party","partyBack","commands","psychic","return","switch","espeon","rhydon","exeg","continue","continueHelp","dome","ursaring","espeonHud","ursaringHud","use","healParty","potion","bag","balls","masterBall","tauros","zapdos","articuno","moltres","noEffect","healed","send"})
                references[name]=new Bitmap(name+".png");
            using(var start=Frame())
            {
                Record(start,"start");
                string directory=Path.GetDirectoryName(folder);
                if(File.Exists(Path.Combine(directory,"menu-keys.txt"))) {InspectMenus(directory);return;}
                if(Label(start,"continue",620,391))
                {
                    // The bottom description is unique to the highlighted Continue option.
                    if(!Label(start,"continueHelp",170,595)) return;
                }
                else if(Label(start,"rhydon",868,82) && Count(start,835,68,290,12,Pink)>32 && !Commands(start)) A();
                else if(Label(start,"send",846,511) && Count(start,805,512,38,32,Red)>8 && Cursor(start)>=2 && Cursor(start)<6) A(1);
                else if(Label(start,"healed",452,470)) A(1);
                else if(Label(start,"noEffect",215,459)) {A(1.4); using(var back=Frame()) {if(Label(back,"bag",345,65)){if(!Potion(-1))return;} else if(!HealParty(-1,b=>Label(b,"healParty",134,564) && Label(b,"partyBack",955,596))) return;}}
                else if(Label(start,"healParty",134,564)) {if(!HealParty(-1,b=>Label(b,"healParty",134,564) && Label(b,"partyBack",955,596))) return;}
                else if(Label(start,"bag",345,65) && Label(start,"potion",144,212)) {if(!Potion(-1)) return;}
                else if(!Party(start) && !Commands(start) && !Label(start,"dome",350,30)) return;
            }
            using(var b=Frame())
            {
                if(Label(b,"continue",620,391))
                {
                    A(2.8);Tap(HAT.TOP);A(8.5);
                }
            }
            using(var dome=Frame())
            {
                if(Label(dome,"dome",350,30))
                {
                    Press(Direction.DOWN_LEFT,1.5,6.5);
                    for(int i=0;i<5;i++) A(.85);
                }
            }
            string stagePath=Path.Combine(Path.GetDirectoryName(folder),"next-action.txt");
            string stage=File.Exists(stagePath)?File.ReadAllText(stagePath).Trim():"";
            if(stage=="observe" || stage=="partner" || stage=="snag-last") File.Delete(stagePath);
            var actors=new HashSet<string>();
            for(int i=0;i<360;i++)
            using(var b=Frame())
            {
                if(Party(b))
                {
                    if(!Replacement(b)){Record(b,"party-check");break;}
                    continue;
                }
                if(Commands(b))
                {
                    Record(b,"command-"+i);
                    string[] enemy = new string[2];
                    for (int row=0; row<2; row++)
                        enemy[row]=new[]{"zapdos","exeg","rhydon","tauros","articuno","moltres"}
                            .FirstOrDefault(name=>Label(b,name,868+22*row,82+98*row));
                    bool topMain=MainAt(b,0), bottomMain=MainAt(b,1);
                    if(!topMain && !bottomMain){Console.WriteLine("主力の場を確認できません");break;}
                    int zap=Array.IndexOf(enemy,"zapdos");
                    if(stage=="snag-last" && zap>=0 && enemy[1-zap]==null)
                    {
                        if(!SnagLast(zap)) Console.WriteLine("ボールまたは相手を再確認してください");
                        break;
                    }
                    if(enemy.Contains(null) && !(stage=="observe" && zap>=0)){Console.WriteLine("相手 "+string.Join("/",enemy));break;}
                    bool espeon=Label(b,"espeon",139,490), ursaring=Label(b,"ursaring",139,490);
                    int topHp=HealthPercent(b,0), bottomHp=HealthPercent(b,1);
                    bool topLow=topMain && topHp<98, bottomLow=bottomMain && bottomHp<98;
                    Console.WriteLine("味方HP "+topHp+"% / "+bottomHp+"%");
                    if(zap>=0 && stage!="observe" && stage!="partner") break;
                    // The first attacker may rely on the second ally's priority item.
                    // With two wounded leads, spend both commands on recovery.
                    bool topActor=(espeon && Label(b,"espeonHud",127,80)) ||
                                  (ursaring && Label(b,"ursaringHud",127,80));
                    bool canDefer=topActor && bottomMain && bottomHp>0 && !(topLow && bottomLow);
                    if((topLow || bottomLow) && !canDefer)
                    {
                        int patient=topLow?0:1;
                        if(!Heal(patient)) break;
                        continue;
                    }
                    if(zap>=0)
                    {
                        string actor=espeon?"espeon":ursaring?"ursaring":"reserve";
                        if(!actors.Add(actor)) break;
                        if(stage=="partner")
                        {
                            // One attack per turn prevents a second move redirecting into Zapdos.
                            if(actors.Count==1 && (espeon || ursaring))
                            {
                                if(!MoveOn(espeon,enemy[1-zap],1-zap)) break;
                            }
                            else if(!SelectGrid(3,Commands)) break;
                            continue;
                        }
                        if(espeon && Bar(b.GetPixel(zap==0?1140:1163,zap==0?115:212)))
                        {
                            if(!MoveOn(true,"zapdos",zap,true)) break;
                        }
                        else break;
                        continue;
                    }
                    int exeg=Array.IndexOf(enemy,"exeg");
                    if(exeg>=0)
                    {
                        int x=967+22*exeg, y=81+98*exeg;
                        int male=Count(b,x,y,31,24,c=>c.B>65 && c.B>c.R+40);
                        int female=Count(b,x,y,31,24,Red);
                        Console.WriteLine("ナッシー "+(female>8 && male<4?"♀":male>8 && female<4?"♂":"判定保留"));
                        if(female<=8 || male>=4) break;
                    }
                    if(!espeon && !ursaring)
                    {
                        if(!SelectGrid(3,Commands)) break;
                        continue;
                    }
                    int rowToHit=Array.IndexOf(enemy,"rhydon");
                    if(rowToHit<0) rowToHit=Array.IndexOf(enemy,"moltres");
                    if(rowToHit<0 && espeon) rowToHit=Array.IndexOf(enemy,"tauros");
                    if(rowToHit<0 && ursaring) rowToHit=Array.IndexOf(enemy,"exeg");
                    if(rowToHit<0) rowToHit=0;
                    if(!MoveOn(espeon,enemy[rowToHit],rowToHit)) break;
                }
                else if(i%2==0)
                {
                    Record(b,"battle-"+i);
                    // B advances messages and does not select attacks.
                    Press(Button.B,.08,.35);
                }
                Thread.Sleep(550);
            }
        }
        finally
        {
            using(var b=Frame()) Record(b,"end");
            foreach(var bitmap in references.Values) bitmap.Dispose();
            references.Clear();
            Console.WriteLine("実機記録 "+folder);
        }
    }
}
Greevil.Run();

