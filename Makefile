.PHONY: test demo bench
test:
	python3 -B -m unittest -v
demo:
	python3 -B fzc.py receipts.fz -o /tmp/fz-receipts
	printf '0 1 4 1 0\n' | /tmp/fz-receipts 5 0
bench:
	python3 -B benchmark.py --runs 21 --out /tmp/fz-native.json
	python3 -B test_batch.py --out /tmp/fz-events.json
