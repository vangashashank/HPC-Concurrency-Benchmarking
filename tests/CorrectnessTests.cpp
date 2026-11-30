#include "ConcurrentAVL.hpp"
#include "ConcurrentBST.hpp"
#include "ConcurrentSkipList.hpp"
#include "ConcurrentTreap.hpp"
#include <algorithm>
#include <atomic>
#include <iostream>
#include <memory>
#include <random>
#include <set>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

namespace {
void require(bool ok, const std::string& message) { if (!ok) throw std::runtime_error(message); }
using Factory = std::unique_ptr<IConcurrentSet>(*)();
std::unique_ptr<IConcurrentSet> bst() { return std::make_unique<ConcurrentBST>(); }
std::unique_ptr<IConcurrentSet> avl() { return std::make_unique<ConcurrentAVL>(); }
std::unique_ptr<IConcurrentSet> treap() { return std::make_unique<ConcurrentTreap>(12345); }
std::unique_ptr<IConcurrentSet> skiplist() { return std::make_unique<ConcurrentSkipList>(12345); }

void basic(Factory factory) {
    auto s=factory();
    require(s->validate() && s->size()==0, "empty structure");
    for (int key : {1, 2'000'000, 5, 3, 7, 6, 8}) require(s->insert(key), "first insertion");
    require(!s->insert(5), "duplicate insertion");
    require(s->size()==7 && s->validate(), "insert invariants");
    for (int key : {1, 2'000'000, 5, 3, 7, 6, 8}) require(s->contains(key), "contains inserted key");
    require(!s->contains(42) && !s->remove(42), "missing key");
    for (int key : {5, 1, 7, 3, 6, 8, 2'000'000}) {
        require(s->remove(key), "remove existing key");
        require(!s->contains(key) && s->validate(), "delete invariants");
    }
    require(s->size()==0 && !s->remove(5), "empty after removal");
}

void oracle(Factory factory) {
    auto s=factory();
    std::set<int> reference;
    std::mt19937 rng(98765);
    std::uniform_int_distribution<int> key(1,2000), op(0,2);
    for (int i=0;i<50'000;++i) {
        int k=key(rng), choice=op(rng);
        bool expected, got;
        if (choice==0) { expected=reference.contains(k); got=s->contains(k); }
        else if (choice==1) { expected=reference.insert(k).second; got=s->insert(k); }
        else { expected=reference.erase(k)!=0; got=s->remove(k); }
        require(got==expected, "oracle operation mismatch");
        if (i%997==0) require(s->validate() && s->size()==reference.size(), "oracle invariant mismatch");
    }
    require(s->validate() && s->size()==reference.size(), "final oracle invariant mismatch");
    for (int k=1;k<=2000;++k) require(s->contains(k)==reference.contains(k), "final membership mismatch");
}

void disjoint(Factory factory) {
    auto s=factory();
    constexpr int threads=8, per_thread=1000;
    std::vector<std::thread> workers;
    for (int t=0;t<threads;++t) workers.emplace_back([&,t] {
        for (int i=1;i<=per_thread;++i) s->insert(t*per_thread+i);
    });
    for (auto& w:workers) w.join();
    require(s->size()==threads*per_thread && s->validate(), "disjoint insert");
    workers.clear();
    for (int t=0;t<threads;++t) workers.emplace_back([&,t] {
        for (int i=1;i<=per_thread;++i) if (i%2==0) s->remove(t*per_thread+i);
    });
    for (auto& w:workers) w.join();
    require(s->size()==threads*per_thread/2 && s->validate(), "disjoint delete");
    for (int k=1;k<=threads*per_thread;++k) require(s->contains(k)==(k%2==1), "disjoint membership");
}

void overlapping(Factory factory) {
    auto s=factory();
    constexpr int threads=8, keys=500;
    std::atomic<int> successes{0};
    std::vector<std::thread> workers;
    for (int t=0;t<threads;++t) workers.emplace_back([&] {
        for (int k=1;k<=keys;++k) successes+=s->insert(k);
    });
    for (auto& w:workers) w.join();
    require(successes==keys && s->size()==keys && s->validate(), "overlapping insert history");
    for (int k=1;k<=keys;++k) require(s->contains(k), "overlapping inserted membership");
    workers.clear(); successes=0;
    for (int t=0;t<threads;++t) workers.emplace_back([&] {
        for (int k=1;k<=keys;++k) successes+=s->remove(k);
    });
    for (auto& w:workers) w.join();
    require(successes==keys && s->size()==0 && s->validate(), "overlapping remove history");
}

void concurrent_mixed(Factory factory) {
    auto s=factory();
    std::vector<std::thread> workers;
    for (int t=0;t<8;++t) workers.emplace_back([&,t] {
        std::mt19937 rng(1000+t);
        std::uniform_int_distribution<int> key(1,1000), op(0,2);
        for (int i=0;i<10'000;++i) {
            int k=key(rng), operation=op(rng);
            if (operation==0) s->contains(k);
            else if (operation==1) s->insert(k);
            else s->remove(k);
        }
    });
    for (auto& w:workers) w.join();
    require(s->validate(), "concurrent mixed invariants");
    std::size_t found=0;
    for (int k=1;k<=1000;++k) found+=s->contains(k);
    require(found==s->size(), "concurrent mixed membership count");
}

void deep_bst() {
    {
        ConcurrentBST s;
        for (int key=1; key<=5000; ++key) require(s.insert(key), "ascending BST insert");
        require(s.validate() && s.size()==5000, "ascending BST validation");
        for (int key=1; key<=5000; ++key) require(s.remove(key), "ascending BST remove");
        require(s.validate() && s.size()==0, "ascending BST empty");
        for (int key=1; key<=5000; ++key) s.insert(key);
    }
    {
        ConcurrentBST s;
        for (int key=5000; key>=1; --key) require(s.insert(key), "descending BST insert");
        require(s.validate() && s.size()==5000, "descending BST validation");
        // Destructor must handle a degenerate left chain without recursion.
    }
}
}

int main() {
    try {
        for (auto [name, factory] : std::vector<std::pair<std::string,Factory>>{{"bst",bst},{"avl",avl},{"treap",treap},{"skiplist",skiplist}}) {
            basic(factory); oracle(factory); disjoint(factory); overlapping(factory); concurrent_mixed(factory);
            std::cout << name << ": passed\n";
        }
        deep_bst();
    } catch (const std::exception& e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
