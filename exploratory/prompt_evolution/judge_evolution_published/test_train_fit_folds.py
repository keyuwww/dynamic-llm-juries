import unittest
from prepare_train_fit_folds import assert_training_keys


class FeedbackIsolationTests(unittest.TestCase):
    def setUp(self):
        self.manifest={'folds':[{'benchmarks':{'bff':{'train':['train-a'],'test':['test-a']},
                                             'mtb':{'train':['train-b'],'test':['test-b']}}} for _ in range(5)]}

    def test_accepts_current_fold_training_only(self):
        assert_training_keys(self.manifest,0,'bff',['train-a'])

    def test_rejects_test_other_benchmark_and_unknown_items(self):
        for key in ['test-a','train-b','unknown']:
            with self.assertRaises(ValueError):assert_training_keys(self.manifest,0,'bff',[key])

    def test_rejects_other_fold_membership(self):
        self.manifest['folds'][1]['benchmarks']['bff']['train']=['test-a']
        self.manifest['folds'][1]['benchmarks']['bff']['test']=['train-a']
        with self.assertRaises(ValueError):assert_training_keys(self.manifest,1,'bff',['train-a'])

    def test_rejects_invalid_fold(self):
        for fold in [-1,5]:
            with self.assertRaises(ValueError):assert_training_keys(self.manifest,fold,'bff',['train-a'])


if __name__=='__main__':unittest.main()
