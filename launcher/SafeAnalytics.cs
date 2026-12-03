// Inicializador do Safe Analytics. Roda da propria pasta, sem instalar nada.
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Safe Analytics")]
[assembly: AssemblyProduct("Safe Analytics")]
[assembly: AssemblyDescription("Analise local e auditavel de dados sigilosos")]
[assembly: AssemblyVersion("0.21.0.0")]
[assembly: AssemblyFileVersion("0.21.0.0")]

static class Program
{
    const string Title = "Safe Analytics";

    [STAThread]
    static int Main(string[] args)
    {
        Application.EnableVisualStyles();
        string root = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
        string python = Path.Combine(root, "runtime", "python", "pythonw.exe");
        if (!File.Exists(python))
        {
            Warn("A pasta \"runtime\" nao foi encontrada. Copie a pasta do Safe Analytics inteira.");
            return 2;
        }
        // Integridade antes de rodar qualquer codigo do pacote. --verificar confere o hash de todos os arquivos.
        bool completa = Array.Exists(args, a => a.Equals("--verificar", StringComparison.OrdinalIgnoreCase));
        Integridade.Resultado conferencia;
        try
        {
            conferencia = Integridade.Verificar(root, completa);
        }
        catch (Exception)
        {
            conferencia = new Integridade.Resultado();
            conferencia.Conferida = true;
            conferencia.Problemas.Add("nao foi possivel ler os arquivos do pacote");
        }
        // Para testes automaticos: --conferir faz so a checagem rapida, e --silencioso responde pelo codigo de saida.
        if (Array.Exists(args, a => a.Equals("--silencioso", StringComparison.OrdinalIgnoreCase)))
        {
            return conferencia.Problemas.Count == 0 ? 0 : 5;
        }
        if (Array.Exists(args, a => a.Equals("--conferir", StringComparison.OrdinalIgnoreCase)) && conferencia.Problemas.Count == 0)
        {
            return 0;
        }
        if (completa)
        {
            string texto = !conferencia.Conferida ? "Este inicializador nao tem manifesto (versao de desenvolvimento)."
                : conferencia.Problemas.Count == 0 ? "Pacote integro: " + conferencia.Arquivos + " arquivos conferidos pelo hash SHA-256."
                : "Problemas encontrados em " + conferencia.Problemas.Count + " arquivo(s):\n" + Integridade.Resumo(conferencia, 15);
            MessageBox.Show(texto, Title + " - verificacao completa", MessageBoxButtons.OK,
                conferencia.Problemas.Count == 0 ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
            return conferencia.Problemas.Count == 0 ? 0 : 5;
        }
        if (conferencia.Problemas.Count > 0)
        {
            DialogResult escolha = MessageBox.Show(
                "A verificacao de integridade encontrou " + conferencia.Problemas.Count + " arquivo(s) alterado(s), ausente(s) ou a mais no pacote:\n\n"
                + Integridade.Resumo(conferencia, 8)
                + "\nIsso indica copia corrompida ou alteracao por terceiros. O recomendado e copiar o pacote de novo da fonte original.\n\nAbrir mesmo assim?",
                Title, MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2);
            if (escolha != DialogResult.Yes)
            {
                return 5;
            }
        }

        bool first;
        using (Mutex mutex = new Mutex(true, "Local\\SafeAnalytics_" + Hash(root), out first))
        {
            if (!first)
            {
                Warn("O Safe Analytics ja esta aberto a partir desta pasta.");
                return 0;
            }
            return Launch(root, python);
        }
    }

    static int Launch(string root, string python)
    {
        string temp = Path.Combine(root, "runtime", "tmp");
        Remove(temp);
        try
        {
            Directory.CreateDirectory(temp);
            Directory.CreateDirectory(Path.Combine(root, "runtime", "graficos"));
        }
        catch (Exception)
        {
            Warn("Nao foi possivel gravar nesta pasta. Verifique se o drive permite escrita.");
            return 3;
        }

        string ready = Path.Combine(temp, "pronto.sinal");
        ProcessStartInfo info = new ProcessStartInfo(python,
            "-B -X utf8 -m safe_analytics.app --workspace \"" + Path.Combine(root, "workspace") + "\"");
        info.UseShellExecute = false;
        info.CreateNoWindow = true;
        info.WorkingDirectory = root;
        info.EnvironmentVariables["TEMP"] = temp;
        info.EnvironmentVariables["TMP"] = temp;
        info.EnvironmentVariables["HOME"] = temp;
        info.EnvironmentVariables["USERPROFILE"] = temp;
        info.EnvironmentVariables["MPLCONFIGDIR"] = Path.Combine(root, "runtime", "graficos");
        info.EnvironmentVariables["SA_READY_FILE"] = ready;

        int code = 1;
        try
        {
            using (Process process = Process.Start(info))
            {
                Application.Run(new Splash(process, ready));
                process.WaitForExit();
                code = process.ExitCode;
            }
        }
        catch (Exception)
        {
            Warn("Nao foi possivel iniciar. A politica de seguranca deste computador pode ter bloqueado o programa.");
            Remove(temp);
            return 4;
        }
        Remove(temp);
        if (code != 0)
        {
            Warn("O programa terminou com erro. Nenhum dado foi exibido nesta mensagem.");
        }
        return code;
    }

    static void Remove(string path)
    {
        for (int attempt = 0; attempt < 5 && Directory.Exists(path); attempt++)
        {
            try { Directory.Delete(path, true); }
            catch (IOException) { Thread.Sleep(600); }
            catch (UnauthorizedAccessException) { Thread.Sleep(600); }
        }
    }

    static string Hash(string text)
    {
        using (SHA256 sha = SHA256.Create())
        {
            return BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(text.ToLowerInvariant()))).Replace("-", "").Substring(0, 24);
        }
    }

    static void Warn(string message)
    {
        MessageBox.Show(message, Title, MessageBoxButtons.OK, MessageBoxIcon.Warning);
    }

    sealed class Splash : Form
    {
        readonly Process process;
        readonly string ready;
        readonly DateTime started = DateTime.UtcNow;

        public Splash(Process process, string ready)
        {
            this.process = process;
            this.ready = ready;
            Text = Title;
            FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(420, 170);
            BackColor = Color.FromArgb(15, 39, 71);
            ShowInTaskbar = true;
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch (Exception) { }

            Label name = new Label();
            name.Text = Title;
            name.ForeColor = Color.White;
            name.Font = new Font("Segoe UI Semibold", 20F);
            name.AutoSize = true;
            name.Location = new Point(30, 34);
            Controls.Add(name);

            Label status = new Label();
            status.Text = "Iniciando com seguranca neste computador...";
            status.ForeColor = Color.FromArgb(201, 214, 232);
            status.Font = new Font("Segoe UI", 10F);
            status.AutoSize = true;
            status.Location = new Point(33, 90);
            Controls.Add(status);

            Panel accent = new Panel();
            accent.BackColor = Color.FromArgb(34, 184, 207);
            accent.Dock = DockStyle.Bottom;
            accent.Height = 4;
            Controls.Add(accent);

            System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
            timer.Interval = 300;
            timer.Tick += delegate
            {
                if (File.Exists(this.ready) || this.process.HasExited || (DateTime.UtcNow - started).TotalSeconds > 150)
                {
                    timer.Stop();
                    Close();
                }
            };
            timer.Start();
        }
    }
}
