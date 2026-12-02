// Verificacao de integridade do pacote portatil, feita pelo inicializador antes de rodar qualquer codigo Python.
//
// O manifesto (runtime\manifesto.txt) lista hash SHA-256 e tamanho de cada arquivo de runtime. O hash do proprio
// manifesto vem gravado neste .exe na geracao do pacote (IntegridadeGerada.Manifesto): trocar o manifesto
// tambem e detectado. A cada abertura: hash completo do programa (app) e do Python (python), e nas bibliotecas
// (lib) tamanho de cada arquivo e nenhum arquivo a mais, que e como se injeta codigo em Python. Com
// --verificar, o hash de todos os arquivos. Sem assinatura digital, isto detecta copia corrompida e alteracao
// por terceiros, mas nao quem troque tambem o .exe: compare o hash do .exe com o publicado.
using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;

static class Integridade
{
    static readonly string[] Ignoradas = { "tmp", "graficos" };

    public sealed class Resultado
    {
        public bool Conferida;
        public readonly List<string> Problemas = new List<string>();
        public int Arquivos;
    }

    static string Sha(string path)
    {
        using (SHA256 sha = SHA256.Create())
        using (FileStream stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
        {
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
        }
    }

    static string Relativo(string runtime, string path)
    {
        return path.Substring(runtime.Length + 1).Replace('\\', '/');
    }

    public static Resultado Verificar(string root, bool completa)
    {
        Resultado resultado = new Resultado();
        string esperado = IntegridadeGerada.Manifesto;
        if (string.IsNullOrEmpty(esperado))
        {
            return resultado; // inicializador de desenvolvimento, sem manifesto
        }
        resultado.Conferida = true;
        string runtime = Path.Combine(root, "runtime");
        string manifesto = Path.Combine(runtime, "manifesto.txt");
        if (!File.Exists(manifesto))
        {
            resultado.Problemas.Add("runtime/manifesto.txt (ausente)");
            return resultado;
        }
        if (Sha(manifesto) != esperado)
        {
            resultado.Problemas.Add("runtime/manifesto.txt (alterado)");
            return resultado;
        }
        Dictionary<string, string[]> lista = new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase);
        foreach (string linha in File.ReadAllLines(manifesto, Encoding.UTF8))
        {
            string[] partes = linha.Split(new[] { ' ' }, 3);
            if (partes.Length == 3)
            {
                lista[partes[2]] = partes;
            }
        }
        resultado.Arquivos = lista.Count;
        HashSet<string> vistos = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (string pasta in new[] { "app", "python", "lib" })
        {
            string base_ = Path.Combine(runtime, pasta);
            if (!Directory.Exists(base_))
            {
                resultado.Problemas.Add("runtime/" + pasta + " (pasta ausente)");
                continue;
            }
            foreach (string arquivo in Directory.EnumerateFiles(base_, "*", SearchOption.AllDirectories))
            {
                string nome = Relativo(runtime, arquivo);
                vistos.Add(nome);
                string[] item;
                if (!lista.TryGetValue(nome, out item))
                {
                    resultado.Problemas.Add(nome + " (a mais)");
                    continue;
                }
                long tamanho = new FileInfo(arquivo).Length;
                if (tamanho.ToString() != item[1])
                {
                    resultado.Problemas.Add(nome + " (alterado)");
                    continue;
                }
                if ((completa || pasta != "lib") && Sha(arquivo) != item[0])
                {
                    resultado.Problemas.Add(nome + " (alterado)");
                }
            }
        }
        foreach (string nome in lista.Keys)
        {
            bool ignorada = false;
            foreach (string pasta in Ignoradas)
            {
                if (nome.StartsWith(pasta + "/", StringComparison.OrdinalIgnoreCase)) { ignorada = true; }
            }
            if (!ignorada && !vistos.Contains(nome) && !nome.Equals("manifesto.txt", StringComparison.OrdinalIgnoreCase))
            {
                resultado.Problemas.Add(nome + " (ausente)");
            }
        }
        return resultado;
    }

    public static string Resumo(Resultado resultado, int limite)
    {
        StringBuilder texto = new StringBuilder();
        for (int i = 0; i < resultado.Problemas.Count && i < limite; i++)
        {
            texto.AppendLine("  " + resultado.Problemas[i]);
        }
        if (resultado.Problemas.Count > limite)
        {
            texto.AppendLine("  e mais " + (resultado.Problemas.Count - limite));
        }
        return texto.ToString();
    }
}
