using System.IO;
using System.Text;
using UnityEngine;
using Verse;

namespace D2Restyle
{
    // Texture parts live in Parts/<name>/Textures. Which ones load is decided by LoadFolders.xml,
    // which RimWorld reads at startup: the settings window rewrites it, so changes apply after a restart.
    public class D2Settings : ModSettings
    {
        public static readonly string[] Parts = { "Items", "Plants", "Animals", "Mechanoids", "Buildings", "Apparel", "HairBeards", "Bodies" };
        public static readonly string[] Labels = { "Items (food, weapons, resources...)", "Plants and trees", "Animals",
            "Mechanoids", "Buildings and furniture", "Apparel", "Hair and beards", "Bodies" };
        public bool[] on = { true, true, true, true, true, true, true, true };

        public override void ExposeData()
        {
            for (int i = 0; i < Parts.Length; i++)
                Scribe_Values.Look(ref on[i], "on_" + Parts[i], true);
        }
    }

    public class D2Mod : Mod
    {
        D2Settings settings;
        bool changed;

        public D2Mod(ModContentPack content) : base(content)
        {
            settings = GetSettings<D2Settings>();
            WriteLoadFolders();
        }

        public override string SettingsCategory() { return "D2 Grounded Restyle"; }

        public override void DoSettingsWindowContents(Rect inRect)
        {
            Listing_Standard l = new Listing_Standard();
            l.Begin(inRect);
            l.Label("Choose which restyled textures to use. Changes apply after restarting the game.");
            l.Gap(12f);
            for (int i = 0; i < D2Settings.Parts.Length; i++)
            {
                bool v = settings.on[i];
                l.CheckboxLabeled(D2Settings.Labels[i], ref v);
                if (v != settings.on[i]) { settings.on[i] = v; changed = true; }
            }
            if (changed)
            {
                l.Gap(12f);
                l.Label("Restart RimWorld to apply.");
            }
            l.End();
        }

        public override void WriteSettings()
        {
            base.WriteSettings();
            WriteLoadFolders();
        }

        void WriteLoadFolders()
        {
            StringBuilder sb = new StringBuilder();
            sb.Append("<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<loadFolders>\n");
            foreach (string ver in new[] { "v1.7", "default" })
            {
                sb.Append("  <" + ver + ">\n    <li>/</li>\n");
                for (int i = 0; i < D2Settings.Parts.Length; i++)
                    if (settings.on[i]) sb.Append("    <li>Parts/" + D2Settings.Parts[i] + "</li>\n");
                sb.Append("  </" + ver + ">\n");
            }
            sb.Append("</loadFolders>\n");
            string path = Path.Combine(Content.RootDir, "LoadFolders.xml");
            string text = sb.ToString();
            if (!File.Exists(path) || File.ReadAllText(path) != text)
                File.WriteAllText(path, text);
        }
    }
}
