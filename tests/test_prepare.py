from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from scripts.prepare import HEADERS, HEADINGS, Blocked, read_ledger, check_edition, parse_document, stage_private

DAY='2026-12-11'; TODAY=date(2026,12,11); ID='fixture_document_not_real'

def example(day=DAY):
    return '\n'.join([f'Date : {day}','Titre : Essai fictif','Statut : Validé par le fondateur, non publié','Sujet politique : exemple','Sujet Zone Grise : exemple','Référence historique : exemple','Texte final','Zone Grise du vendredi 11 décembre 2026',*[line for h in HEADINGS for line in (h,'\n','mot '*140+'<b>')],'Sources','Source fictive','https://example.org/source'])

def ledger(status='Validé',legal='Validé'):
    head=['']*26
    for i,v in HEADERS.items():head[i]=v
    row=['']*26
    for i,v in {0:DAY,1:'Essai fictif',2:status,21:f'https://docs.google.com/document/d/{ID}/edit',24:legal}.items():row[i]=v
    return [head,row]

class PrepareTest(unittest.TestCase):
    def check(self,text=None,values=None):
        return check_edition(text or example(),DAY,ID,read_ledger(values or ledger(),TODAY),TODAY)
    def test_extract(self):
        e,r=self.check()
        self.assertEqual(set(e),{'date','title','movements'});self.assertEqual(len(e['movements']),3)
        self.assertEqual(r['sources'],1);self.assertTrue(r['eligible']);self.assertNotIn('https://',str(e));self.assertNotIn('Statut',str(e))
    def test_archived_blocked(self):
        e,r=self.check(values=ledger('Archivé','À contrôler'))
        self.assertFalse(r['eligible'])
        with TemporaryDirectory() as d:
            with self.assertRaises(Blocked):stage_private(e,r,{},d)
            self.assertFalse(list(Path(d).iterdir()))
    def test_legal_blocked(self):
        self.assertFalse(self.check(values=ledger('Validé','Bloqué'))[1]['eligible'])
    def test_founder_missing(self):
        self.assertFalse(self.check(example().replace('Validé par le fondateur','Non validé par le fondateur'))[1]['eligible'])
    def test_dates(self):
        with self.assertRaises(Blocked):self.check(example().replace('vendredi 11','jeudi 10'))
        with self.assertRaises(Blocked):parse_document(example('2026-12-12'),'2026-12-12',TODAY)
    def test_duplicate(self):
        v=ledger();v.append(v[1][:])
        with self.assertRaises(Blocked):read_ledger(v,TODAY)
        with self.assertRaises(Blocked):self.check(example().replace('I. La colère','I. La colère\nI. La colère'))
    def test_order_and_words(self):
        with self.assertRaises(Blocked):self.check(example().replace('I. La colère','II. Le mystère'))
        with self.assertRaises(Blocked):self.check(example().replace('mot '*140,'mot '))
    def test_missing_sources(self):
        with self.assertRaises(Blocked):self.check(example().replace('https://example.org/source','aucun lien'))
    def test_title_and_link(self):
        v=ledger();v[1][21]='https://docs.google.com/document/d/other/edit'
        with self.assertRaises(Blocked):self.check(values=v)
        with self.assertRaises(Blocked):self.check(example().replace('Essai fictif','Autre titre'))
    def test_private_leak(self):
        with self.assertRaises(Blocked):self.check(example().replace('<b>','example@example.org',1))
    def test_idempotence_and_conflict(self):
        e,r=self.check();rows=read_ledger(ledger(),TODAY)
        with TemporaryDirectory() as d:
            self.assertEqual(stage_private(e,r,rows,d),'préparée localement')
            self.assertEqual(stage_private(e,r,rows,d),'identique')
            e['title']='autre'
            with self.assertRaises(Blocked):stage_private(e,r,rows,d)
    def test_previous_publication_block(self):
        e,r=self.check();rows=read_ledger(ledger(),TODAY);rows['2026-12-10']=['','','Publié']
        with TemporaryDirectory() as d:
            with self.assertRaises(Blocked):stage_private(e,r,rows,d)

if __name__=='__main__':unittest.main()
